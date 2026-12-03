#!/usr/bin/env python3
"""Run every *_expectations/ InLaw suite against the configured database. (NPDV-554)

Usage:
    DUCKDB_FILE=saw_cache/npd.duckdb NPD_PROFILE=nationwide python run_all_expectations.py

Env:
    DUCKDB_FILE        consolidated DuckDB with fhir_resources(id, resource JSON)
    DUCKDB_CACHE_DIR   dir of per-resource {Type}.duckdb files (DuckDBHelper tests)
    NPD_PROFILE        "nationwide" (default; count thresholds ~ national baselines)
                       or "small" (wide bounds for a laptop/state subset)

Data prep:
    # 1. laptop / single-state set:
    fhir_tablesaw/scripts/go_fast.py <ndjson_dir>          # per-resource DuckDBs
    python consolidate_duckdb.py <ndjson_dir> saw_cache/npd.duckdb
    NPD_PROFILE=small python run_all_expectations.py
    # 2. nationwide / cloud (big machine): download the 8 files from
    #    directory.cms.gov/downloads, decompress one-at-a-time (~42GB raw),
    #    go_fast each, consolidate, then NPD_PROFILE=nationwide. The count
    #    thresholds in build_config() are set to the known national baselines.
"""
import os
import sys
import glob

ROOT = os.path.dirname(os.path.abspath(__file__))
for _p in (ROOT, os.path.join(ROOT, "fhir_tablesaw", "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from sqlalchemy import create_engine  # noqa: E402
from src.fhir_tablesaw_3tier.env import load_dotenv  # noqa: E402
from src.utils.inlaw import InLaw  # noqa: E402


# Count baselines from the nationwide directory.cms.gov download (2026-11, verified
# in NPDV-528): Practitioner 7.54M, PractitionerRole 11.19M, Location 2.57M,
# Organization 2.07M, Endpoint 1.27M, OrganizationAffiliation 495k, HealthcareService
# 54k, InsurancePlan 7.5k. Ranges are ~baseline ±45% to flag major ingestion drift.
def build_config(schema, cache_dir, profile="nationwide"):
    """Config consumed by the InLaw tests.

    profile="nationwide" sets count/volume bounds to realistic ranges around the
    known national baselines; profile="small" uses wide bounds so a tiny
    laptop/state dataset still runs green. Ratio thresholds (gender, language,
    URL quality, etc.) are percentages and the same for both profiles.
    """
    big = 10_000_000_000
    if profile == "small":
        counts = {
            "min_expected_rows": 1, "max_expected_rows": big,
            "min_total_practitioners": 1, "max_total_practitioners": big,
            "min_total_organizations": 1, "max_total_organizations": big,
            "min_total_locations": 1, "max_total_locations": big,
            "min_provider_orgs": 0, "max_provider_orgs": big,
            "min_taxonomy_codes": 0, "max_taxonomy_codes": big,
        }
    else:  # nationwide
        counts = {
            "min_expected_rows": 4_000_000, "max_expected_rows": 12_000_000,       # Practitioner ~7.54M
            "min_total_practitioners": 4_000_000, "max_total_practitioners": 12_000_000,
            "min_total_organizations": 1_000_000, "max_total_organizations": 4_000_000,  # ~2.07M
            "min_total_locations": 1_300_000, "max_total_locations": 5_000_000,    # ~2.57M
            "min_provider_orgs": 300_000, "max_provider_orgs": 3_000_000,
            "min_taxonomy_codes": 5_000_000, "max_taxonomy_codes": 30_000_000,     # ~11.19M roles x specialties
        }
    return {
        "schema": schema,
        # FHIRTableSaw produces singular table names
        "practitioner_table": "practitioner",
        "organization_table": "organization",
        "clinical_organization_table": "clinical_organization",
        "location_table": "location",
        "endpoint_table": "endpoint",
        "practitioner_role_table": "practitioner_role",
        "organization_affiliation_table": "organization_affiliation",
        # DuckDB raw-resource path (per-resource {resource_type}.duckdb with fhir_resources)
        "cache_dir": cache_dir, "duckdb_path": cache_dir,
        # NPDV-434: NPD must cover the full NPPES pharmacy-org set (0 = strict)
        "max_pharmacy_shortfall": 0,
        **counts,
    }


def main():
    load_dotenv()
    # DuckDB-centric: all expectations query the consolidated fhir_resources(id, resource JSON)
    # built by consolidate_duckdb.py from go_fast's per-resource DuckDBs.
    duckdb_file = os.environ.get("DUCKDB_FILE", os.path.join(ROOT, "saw_cache", "npd.duckdb"))
    engine = create_engine(f"duckdb:///{duckdb_file}")
    schema = "main"  # DuckDB default schema
    cache_dir = os.environ.get("DUCKDB_CACHE_DIR", os.path.dirname(duckdb_file))
    profile = os.environ.get("NPD_PROFILE", "nationwide")  # "nationwide" | "small"
    config = build_config(schema, cache_dir, profile)
    print(f"profile={profile}")

    dirs = sorted(d for d in glob.glob(os.path.join(ROOT, "*_expectations")) if os.path.isdir(d))
    total = {"passed": 0, "failed": 0, "errors": 0}
    print(f"DuckDB: {duckdb_file}  schema={schema}  cache_dir={cache_dir}")
    for d in dirs:
        name = os.path.basename(d)
        # Pass explicit validate_*.py files: run_all's inlaw_dir discovery is broken upstream
        # (it scans the inlaw module namespace), but the inlaw_files path uses
        # get_classes_from_file() which correctly finds src.utils.inlaw.InLaw subclasses.
        files = sorted(glob.glob(os.path.join(d, "validate_*.py")))
        if not files:
            continue
        print(f"\n===== {name} ({len(files)} files) =====")
        try:
            r = InLaw.run_all(engine=engine, inlaw_files=files, config=config)
        except Exception as e:  # run_all raises InlawError when failures occur; parse the summary
            r = getattr(e, "results", None) or {}
            if not isinstance(r, dict) or not r:
                import re as _re
                m = _re.search(r"(\d+) passed(?:.*?(\d+) failed)?(?:.*?(\d+) errors)?", str(e))
                if m:
                    r = {"passed": int(m.group(1)), "failed": int(m.group(2) or 0), "errors": int(m.group(3) or 0)}
                else:
                    r = {"passed": 0, "failed": 0, "errors": 0}
                    print(f"  [run_all raised] {type(e).__name__}: {str(e)[:150]}")
        for k in total:
            total[k] += int(r.get(k, 0)) if isinstance(r, dict) else 0
        if isinstance(r, dict) and r:
            print(f"  passed={r.get('passed')} failed={r.get('failed')} errors={r.get('errors')}")
    print(f"\n===== TOTAL  passed={total['passed']} failed={total['failed']} errors={total['errors']} =====")
    sys.exit(1 if (total["failed"] or total["errors"]) else 0)


if __name__ == "__main__":
    main()
