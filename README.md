# National Provider Directory Data Expectations

This directory contains InLaw-based data validation tests organized by FHIR resource type for use in the National Provider Directory Project

## Structure

Each resource type has its own subdirectory containing:
- `run_expectations.py` - Runner script that executes all tests in the directory
- Individual validation test files (e.g., `validate_*.py`)

## Current Validation Suites

### Practitioner Expectations

Located in `practitioner_expectations/`

Validates:
- Row count is within expected range
- NPI values are properly formatted (10 digits)
- NPI values are unique (no duplicates)
- Required fields are present (resource_uuid, last_name)

**Run with:**
```bash
python dataexpectations/practitioner_expectations/run_expectations.py
```

## Creating New Validation Suites

1. Create a new directory for the resource type:
   ```bash
   mkdir -p dataexpectations/resource_name_expectations
   touch dataexpectations/resource_name_expectations/__init__.py
   ```

2. Copy and adapt the runner script from `practitioner_expectations/run_expectations.py`

3. Create validation test files following the InLaw pattern

4. Run your validation suite:
   ```bash
   python dataexpectations/resource_name_expectations/run_expectations.py
   ```

## Writing Validation Tests

Each validation test should:
- Inherit from `InLaw`
- Define a descriptive `title` attribute
- Implement a `run(engine, config)` staticmethod
- Return `True` for success or an error message string for failure

Example:
```python
from src.utils.inlaw import InLaw
from src.utils.dbtable import DBTable

class ValidateMyData(InLaw):
    title = "My data should meet criteria"
    
    @staticmethod
    def run(engine, config=None):
        if config is None:
            return "SKIPPED: No config provided"
        
        my_table = DBTable(
            schema=config['schema'],
            table=config['my_table']
        )
        
        sql = f"SELECT COUNT(*) AS count FROM {my_table} WHERE invalid_condition"
        gx_df = InLaw.to_gx_dataframe(sql, engine)
        
        result = gx_df.expect_column_values_to_be_between(
            column="count",
            min_value=0,
            max_value=0
        )
        
        return True if result.success else "Validation failed"
```

## Documentation

- See [DATA_VALIDATION.md](DATA_VALIDATION.md) for quick start guide
- See [AI_Instructions/InLaw.md](AI_Instructions/InLaw.md) for detailed InLaw documentation
- See [AI_Instructions/DBTable.md](AI_Instructions/DBTable.md) for DBTable documentation

### FHIR Resource Modeling References

- [AI_Instructions/ThreeLayerApproach.md](AI_Instructions/ThreeLayerApproach.md) - NDH/FHIR relational bridge architecture
- [AI_Instructions/Practitioner.md](AI_Instructions/Practitioner.md) - Practitioner resource model
- [AI_Instructions/PractionerRole.md](AI_Instructions/PractionerRole.md) - PractitionerRole resource model
- [AI_Instructions/OrganizationClinical.md](AI_Instructions/OrganizationClinical.md) - Clinical Organization model
- [AI_Instructions/OrganizationAffiliation.md](AI_Instructions/OrganizationAffiliation.md) - OrganizationAffiliation resource model
- [AI_Instructions/Location.md](AI_Instructions/Location.md) - Location resource model
- [AI_Instructions/Endpoint.md](AI_Instructions/Endpoint.md) - Endpoint resource model

### Test Design References

- [NeededExpectations.md](NeededExpectations.md) - The 17 core expectations
- [AI_Instructions/OtherTests.md](AI_Instructions/OtherTests.md) - Proposed interoperability/trust tests
- [AI_Instructions/PortInLaw.md](AI_Instructions/PortInLaw.md) - History of the InLaw port
- [AI_Instructions/ReadMe.md](AI_Instructions/ReadMe.md) - Default AI tooling policy

---

## Running the expectations (NPDV-554)

The expectations run against a DuckDB `fhir_resources(id, resource JSON)` table built
from NDH / Plan-Net NDJSON by the [FHIRTableSaw](https://github.com/ftrotter-gov/FHIRTableSaw)
submodule.

### First-time setup
```bash
git clone --recurse-submodules https://github.com/ftrotter-gov/npd_data_expectations.git
cd npd_data_expectations
git submodule update --init            # pulls fhir_tablesaw/ (the src/ substrate)
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt        # pins great-expectations==0.18.22 + numpy<2
```
`src/` is a symlink to `fhir_tablesaw/src` (a `conftest.py` path-bootstrap covers
platforms without symlinks).

### Load data and run
```bash
# 1. a laptop / single-state NDJSON set (fast):
python fhir_tablesaw/scripts/go_fast.py /path/to/ndjson_dir       # -> per-resource DuckDBs
python consolidate_duckdb.py /path/to/ndjson_dir saw_cache/npd.duckdb
DUCKDB_FILE=saw_cache/npd.duckdb DUCKDB_CACHE_DIR=/path/to/ndjson_dir \
  NPD_PROFILE=small python run_all_expectations.py

# 2. nationwide (big machine): download the 8 files from directory.cms.gov/downloads,
#    decompress (~42GB raw), go_fast each, consolidate, then NPD_PROFILE=nationwide.
```

### NPDV-434 pharmacy ↔ NPPES
```bash
python load_nppes_pharmacy.py --duckdb saw_cache/npd.duckdb --fixture      # or --puf <NPPES CSV>
```

### Add your own expectation
See [ADDING_EXPECTATIONS.md](ADDING_EXPECTATIONS.md) — it's a copy-paste InLaw class.
