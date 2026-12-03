"""
NPDV-434: Pharmacy searches should match the NPPES PUF.

Expectation: the set of organizations carrying a Pharmacy NUCC taxonomy code
(NUCC grouping 3336*) in the NPD directory should COVER the pharmacy-organization
set from the raw NPPES PUF. A provider-directory search for pharmacy orgs must
return at least the same results as a query against raw NPPES.

Reference data: table `nppes_pharmacy_org(npi)` loaded by load_nppes_pharmacy.py
(from the public NPPES PUF, or a fixture for testing).
"""
from src.utils.inlaw import InLaw

PHARMACY_PREFIX = "3336"  # NUCC Pharmacy grouping

# NPD pharmacy orgs = Organization resources whose type.coding carries a 3336* code,
# keyed by their NPI identifier. (Correlated EXISTS over the NDH type[].coding[] arrays.)
_NPD_PHARMACY_NPI_SQL = f"""
    SELECT DISTINCT json_extract_string(ident, '$.value') AS npi
    FROM fhir_resources AS o,
         unnest(json_extract(o.resource, '$.identifier[*]')) AS ident
    WHERE json_extract_string(o.resource, '$.resourceType') = 'Organization'
      AND json_extract_string(ident, '$.system') LIKE '%/npi%'
      AND json_extract_string(ident, '$.value') IS NOT NULL
      AND EXISTS (
          SELECT 1
          FROM unnest(json_extract(o.resource, '$.type[*]')) AS tp,
               unnest(json_extract(tp, '$.coding[*]')) AS cd
          WHERE json_extract_string(cd, '$.code') LIKE '{PHARMACY_PREFIX}%'
      )
"""


class ValidatePharmacyNppesCoverage(InLaw):
    """NPD pharmacy orgs must cover the NPPES pharmacy-org set (NPDV-434)."""

    title = "Pharmacy orgs in NPD should cover the NPPES pharmacy-org set (NPDV-434)"

    @staticmethod
    def run(engine, config: dict | None = None):
        if config is None:
            return "SKIPPED: No config provided"

        # NPPES reference set (loaded by load_nppes_pharmacy.py)
        try:
            nppes_df = InLaw.to_gx_dataframe(
                "SELECT DISTINCT CAST(npi AS VARCHAR) AS npi FROM nppes_pharmacy_org WHERE npi IS NOT NULL",
                engine,
            ).active_batch.data.dataframe
        except Exception:
            return ("SKIPPED: nppes_pharmacy_org reference table not found — "
                    "load it with load_nppes_pharmacy.py (--puf <NPPES CSV> or --fixture)")

        npd_df = InLaw.to_gx_dataframe(_NPD_PHARMACY_NPI_SQL, engine).active_batch.data.dataframe

        nppes = {str(x) for x in nppes_df["npi"].tolist()}
        npd = {str(x) for x in npd_df["npi"].tolist()}
        if not nppes:
            return "SKIPPED: nppes_pharmacy_org is empty"

        missing = nppes - npd
        tolerance = config.get("max_pharmacy_shortfall", 0)
        if len(missing) <= tolerance:
            return True
        pct = 100.0 * len(missing) / len(nppes)
        sample = sorted(missing)[:10]
        return (f"NPD is missing {len(missing)}/{len(nppes)} ({pct:.1f}%) pharmacy orgs "
                f"present in NPPES (NPI e.g. {sample})")
