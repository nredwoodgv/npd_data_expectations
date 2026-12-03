# Adding a Data Expectation

This project tracks **expectations vs. reality** in the NPD directory data. Each
expectation is a small [InLaw](https://github.com/ftrotter-gov/FHIRTableSaw) /
Great Expectations class that runs one SQL query against a DuckDB table and passes
or fails. Adding a new one is a copy-paste.

## The data model

Everything runs against a single DuckDB table **`fhir_resources(id BIGINT, resource JSON)`**
— one row per FHIR resource, all 8 NDH types in one table. You query the JSON with
DuckDB's JSON functions:

```sql
-- scalar fields
json_extract_string(resource, '$.resourceType')          -- 'Practitioner', 'Organization', ...
json_extract_string(resource, '$.name[0].family')
-- iterate a JSON array: json_extract(..., '$.path[*]') returns a LIST, then UNNEST it
SELECT unnest(json_extract(resource, '$.identifier[*]')) AS ident FROM fhir_resources ...
```

> **DuckDB gotcha:** to `UNNEST` a JSON array you must add `[*]` to the path
> (`json_extract(resource, '$.telecom[*]')`), otherwise you get
> *"UNNEST requires a single list or array as input."* Use `lambda x: ...` (not `x -> ...`)
> inside `list_transform`.

## The pattern

Create `whatever_expectations/validate_my_thing.py`:

```python
from src.utils.inlaw import InLaw


class ValidateMyThing(InLaw):
    title = "Short human-readable statement of the expectation"

    @staticmethod
    def run(engine, config: dict | None = None):
        if config is None:
            return "SKIPPED: No config provided"

        sql = """
            SELECT COUNT(*) AS bad_count
            FROM fhir_resources
            WHERE json_extract_string(resource, '$.resourceType') = 'Practitioner'
              AND json_extract_string(resource, '$.gender') IS NULL
        """
        gx_df = InLaw.to_gx_dataframe(sql, engine)          # -> GX validator
        result = gx_df.expect_column_values_to_be_between(
            column="bad_count", min_value=0, max_value=0,
        )
        if result.success:
            return True
        return "Found practitioners with no gender"         # fail message
```

Rules:
- Subclass `InLaw`, set `title`, implement `@staticmethod run(engine, config=None)`.
- Return `True` to pass, or a **string** describing the failure.
- Read tunable thresholds from `config` (e.g. `config.get("min_total_practitioners")`),
  so the same test works on a laptop subset and nationwide — see `build_config()` in
  `run_all_expectations.py` and the `NPD_PROFILE` (`small` | `nationwide`) env.
- For richer logic, read the pandas frame directly: `gx_df.active_batch.data.dataframe`.

That's it — the runner auto-discovers every `validate_*.py` in each `*_expectations/`
directory.

## Run it

```bash
DUCKDB_FILE=saw_cache/npd.duckdb NPD_PROFILE=small python run_all_expectations.py
```

See `README.md` for first-time setup (submodule + venv + loading data).
