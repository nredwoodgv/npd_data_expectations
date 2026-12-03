"""
Validate required fields in Practitioner table.
"""
from src.utils.inlaw import InLaw
from src.utils.dbtable import DBTable


class ValidateResourceUuid(InLaw):
    """Validate that all practitioners have a resource_uuid."""
    
    title = "All practitioners should have a resource_uuid"
    
    @staticmethod
    def run(engine, config: dict | None = None):
        """
        Run resource_uuid validation test.
        
        Args:
            engine: SQLAlchemy engine for database connection
            config: Configuration dictionary containing schema and table names
        
        Returns:
            True if test passes, error message string if test fails
        """
        if config is None:
            return "SKIPPED: No config provided"
        
        # fhir_resources JSON: the resource id stands in for resource_uuid
        sql = """
            SELECT COUNT(*) AS null_uuid_count
            FROM fhir_resources
            WHERE json_extract_string(resource, '$.resourceType') = 'Practitioner'
              AND json_extract_string(resource, '$.id') IS NULL
        """
        gx_df = InLaw.to_gx_dataframe(sql, engine)
        
        # Expect exactly 0 null resource_uuids
        result = gx_df.expect_column_values_to_be_between(
            column="null_uuid_count",
            min_value=0,
            max_value=0
        )
        
        if result.success:
            return True
        return "Found practitioners with NULL resource_uuid"


class ValidateLastName(InLaw):
    """Validate that practitioners have last names."""
    
    title = "Practitioners should have last names"
    
    @staticmethod
    def run(engine, config: dict | None = None):
        """
        Run last_name validation test.
        
        Args:
            engine: SQLAlchemy engine for database connection
            config: Configuration dictionary containing schema and table names
        
        Returns:
            True if test passes, error message string if test fails
        """
        if config is None:
            return "SKIPPED: No config provided"
        
        # Practitioner.name[0].family in the fhir_resources JSON
        sql = """
            SELECT COUNT(*) AS missing_last_name_count
            FROM fhir_resources
            WHERE json_extract_string(resource, '$.resourceType') = 'Practitioner'
              AND (json_extract_string(resource, '$.name[0].family') IS NULL
                   OR TRIM(json_extract_string(resource, '$.name[0].family')) = '')
        """
        gx_df = InLaw.to_gx_dataframe(sql, engine)

        # expect 0 missing last names (threshold can be relaxed via config later)
        result = gx_df.expect_column_values_to_be_between(
            column="missing_last_name_count",
            min_value=0,
            max_value=0
        )
        
        if result.success:
            return True
        return "Found practitioners without last names"
