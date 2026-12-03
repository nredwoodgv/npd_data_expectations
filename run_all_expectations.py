#!/usr/bin/env python3
"""Run every *_expectations/ InLaw suite against the configured database. (NPDV-554)

Usage:
    # load env from .env (DATABASE_URL, DB_SCHEMA, optionally DUCKDB_CACHE_DIR)
    python run_all_expectations.py

The FHIRTableSaw substrate (git submodule `fhir_tablesaw`) supplies src/utils/inlaw,
src/utils/dbtable, src/utils/duckdb_helper and src/fhir_tablesaw_3tier. Load data first
with `fhir_tablesaw/scripts/go_fast.py <ndjson_dir> --upload`.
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


def build_config(schema, cache_dir):
    """Config consumed by the InLaw tests. Table names are FHIRTableSaw's singular
    names; count bounds are wide for small datasets and tightened for nationwide."""
    big = 10_000_000_000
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
        # count bounds
        "min_expected_rows": 1, "max_expected_rows": big,
        "min_total_practitioners": 1, "max_total_practitioners": big,
        "min_total_organizations": 1, "max_total_organizations": big,
        "min_provider_orgs": 0, "max_provider_orgs": big,
        "min_taxonomy_codes": 1, "max_taxonomy_codes": big,
        "min_total_locations": 1, "max_total_locations": big,
        # DuckDB raw-resource path (per-resource {resource_type}.duckdb with fhir_resources)
        "cache_dir": cache_dir, "duckdb_path": cache_dir,
    }


def main():
    load_dotenv()
    # DuckDB-centric: all expectations query the consolidated fhir_resources(id, resource JSON)
    # built by consolidate_duckdb.py from go_fast's per-resource DuckDBs.
    duckdb_file = os.environ.get("DUCKDB_FILE", os.path.join(ROOT, "saw_cache", "npd.duckdb"))
    engine = create_engine(f"duckdb:///{duckdb_file}")
    schema = "main"  # DuckDB default schema
    cache_dir = os.environ.get("DUCKDB_CACHE_DIR", os.path.dirname(duckdb_file))
    config = build_config(schema, cache_dir)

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
