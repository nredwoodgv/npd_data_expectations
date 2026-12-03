#!/usr/bin/env python3
"""Load the NPPES pharmacy-organization reference set into a DuckDB table
`nppes_pharmacy_org(npi)` for the NPDV-434 expectation.

Pharmacy = NUCC taxonomy grouping 3336* (Pharmacy + all subtypes), entity type 2.
The authoritative source is the public NPPES PUF (download.cms.gov/nppes). The full
dissemination CSV is ~9GB, so the real load is a deferred/big-machine step; a small
synthetic fixture lets the expectation run + be unit-tested without it.

Usage:
    # full (reproducible) load from the NPPES PUF main CSV:
    python load_nppes_pharmacy.py --duckdb saw_cache/npd.duckdb --puf /path/npidata_pfile_*.csv
    # small synthetic fixture (for tests / demo without the 9GB download):
    python load_nppes_pharmacy.py --duckdb saw_cache/npd.duckdb --fixture
"""
import argparse
import duckdb

PHARMACY_PREFIX = "3336"  # NUCC Pharmacy grouping (333600000X + 3336C/H/I/L/M/N/S subtypes)
# representative synthetic pharmacy-org NPIs (valid 10-digit, not real) for the fixture
FIXTURE_NPIS = ["1003000001", "1003000002", "1003000003", "1003000004", "1003000005"]


def load_fixture(con):
    con.execute("CREATE OR REPLACE TABLE nppes_pharmacy_org (npi VARCHAR)")
    con.executemany("INSERT INTO nppes_pharmacy_org VALUES (?)", [(n,) for n in FIXTURE_NPIS])
    return len(FIXTURE_NPIS)


def load_puf(con, puf_csv):
    # NPPES main file: NPI, "Entity Type Code", "Healthcare Provider Taxonomy Code_1".."_15"
    tax_cols = " OR ".join(
        f'"Healthcare Provider Taxonomy Code_{i}" LIKE \'{PHARMACY_PREFIX}%\'' for i in range(1, 16)
    )
    con.execute(f"""
        CREATE OR REPLACE TABLE nppes_pharmacy_org AS
        SELECT DISTINCT CAST(NPI AS VARCHAR) AS npi
        FROM read_csv_auto('{puf_csv}', header=true, all_varchar=true, ignore_errors=true)
        WHERE "Entity Type Code" = '2' AND ({tax_cols})
    """)
    return con.execute("SELECT count(*) FROM nppes_pharmacy_org").fetchone()[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--duckdb", required=True, help="target DuckDB (e.g. saw_cache/npd.duckdb)")
    ap.add_argument("--puf", help="NPPES PUF main CSV (npidata_pfile_*.csv)")
    ap.add_argument("--fixture", action="store_true", help="load a small synthetic fixture instead")
    a = ap.parse_args()
    con = duckdb.connect(a.duckdb)
    if a.fixture:
        n = load_fixture(con)
        print(f"loaded {n} synthetic pharmacy-org NPIs -> nppes_pharmacy_org in {a.duckdb}")
    elif a.puf:
        n = load_puf(con, a.puf)
        print(f"loaded {n} NPPES pharmacy-org NPIs from {a.puf} -> nppes_pharmacy_org in {a.duckdb}")
    else:
        ap.error("pass --puf <csv> or --fixture")
    con.close()


if __name__ == "__main__":
    main()
