"""OpenFDA Drug Label API client.

Queries the official FDA drug labeling endpoint to fetch indications,
dosage, warnings, and adverse reactions.
"""

import time
from typing import Any, Dict, Optional
import httpx

from app.core.config import settings
from app.core.logging import log_operation, logger

# ---------------------------------------------------------------------------
# Endpoint constants
# ---------------------------------------------------------------------------
OPENFDA_LABEL_URL = "https://api.fda.gov/drug/label.json"
HTTP_TIMEOUT = 10.0


class FDALabelClient:
    """Async client for OpenFDA drug label API."""

    def __init__(self) -> None:
        """Initializes the client; attaches the OpenFDA API key if available."""
        self.api_key: Optional[str] = settings.OPENFDA_API_KEY

    async def fetch_label(self, drug_name: str) -> Optional[Dict[str, Any]]:
        """Queries OpenFDA for drug label details by brand or generic name.

        Args:
            drug_name: The name of the oncology drug to search.

        Returns:
            A parsed dictionary with keys: brand_name, generic_name,
            indications_and_usage, dosage_and_administration,
            warnings_and_precautions, adverse_reactions, spl_id,
            or None if the drug is not found or API call fails.
        """
        # Exact/phrase match search query
        query = f'openfda.brand_name:"{drug_name}" OR openfda.generic_name:"{drug_name}"'
        params: Dict[str, Any] = {
            "search": query,
            "limit": 1,
        }
        if self.api_key and self.api_key != "mock_key":
            params["api_key"] = self.api_key

        start = time.time()
        try:
            async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
                response = await client.get(OPENFDA_LABEL_URL, params=params)
                if response.status_code == 404:
                    logger.info(f"Drug label not found in OpenFDA: '{drug_name}'")
                    return None
                response.raise_for_status()
                data = response.json()
        except Exception as exc:
            logger.error(f"OpenFDA API call failed for '{drug_name}': {exc}")
            return None

        results = data.get("results", [])
        if not results:
            return None

        result = results[0]
        openfda = result.get("openfda", {})

        # Extract brand/generic names (typically arrays in openfda block)
        brand_name = openfda.get("brand_name", [None])[0]
        generic_name = openfda.get("generic_name", [None])[0]

        # Extract relevant text sections (which are typically lists of strings)
        def _get_section(field_name: str) -> Optional[str]:
            section_data = result.get(field_name)
            if not section_data:
                return None
            if isinstance(section_data, list):
                return "\n".join(section_data).strip()
            return str(section_data).strip()

        indications = _get_section("indications_and_usage")
        dosage = _get_section("dosage_and_administration")
        warnings = _get_section("warnings_and_precautions")
        adverse_reactions = _get_section("adverse_reactions")
        spl_id = result.get("id")

        log_operation(
            module="fda_label",
            input_summary=f"drug={drug_name}",
            output_summary=f"found=True, brand={brand_name}, generic={generic_name}",
            duration_ms=int((time.time() - start) * 1000),
            message="OpenFDA label query completed",
        )

        return {
            "brand_name": brand_name,
            "generic_name": generic_name,
            "indications_and_usage": indications,
            "dosage_and_administration": dosage,
            "warnings_and_precautions": warnings,
            "adverse_reactions": adverse_reactions,
            "spl_id": spl_id,
        }


# Module-level singleton
fda_label_client = FDALabelClient()
