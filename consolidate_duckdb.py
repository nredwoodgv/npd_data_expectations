#!/usr/bin/env python3
"""Consolidate go_fast's per-resource DuckDB files into ONE DuckDB with a single
`fhir_resources(id, resource JSON)` table holding every resource type. (NPDV-554)

Usage:
    python consolidate_duckdb.py <cache_dir_with_per_resource_duckdbs> <out.duckdb>
"""
import duckdb
import glob
import os
import sys

cache_dir = sys.argv[1]
out = sys.argv[2]
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
if os.path.exists(out):
    os.remove(out)

con = duckdb.connect(out)
con.execute("CREATE TABLE fhir_resources (id BIGINT, resource JSON)")
srcs = [f for f in sorted(glob.glob(os.path.join(cache_dir, "*.duckdb")))
        if os.path.abspath(f) != os.path.abspath(out)]
for i, f in enumerate(srcs):
    con.execute(f"ATTACH '{f}' AS s{i} (READ_ONLY)")
    con.execute(f"INSERT INTO fhir_resources (resource) SELECT resource FROM s{i}.fhir_resources")
    con.execute(f"DETACH s{i}")
total = con.execute("SELECT count(*) FROM fhir_resources").fetchone()[0]
by_type = con.execute(
    "SELECT json_extract_string(resource,'$.resourceType') t, count(*) "
    "FROM fhir_resources GROUP BY t ORDER BY 2 DESC").fetchall()
con.close()
print(f"consolidated {len(srcs)} files -> {out}  ({total} resources)")
for t, n in by_type:
    print(f"  {t}: {n}")
