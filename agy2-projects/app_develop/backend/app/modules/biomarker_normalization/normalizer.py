"""Biomarker normalization service.

Implements a three-tiered lookup strategy:
  1. Static KB    – instant, zero-cost alias resolution (confidence 1.0)
  2. NCBI Gene API – external REST lookup for gene symbols (confidence 0.85)
  3. Claude LLM   – last-resort semantic inference (confidence 0.65, review required)

The normalizer is stateless and can be reused across requests.
"""

import asyncio
import time
from typing import Any, Dict, List, Optional

import httpx

from app.core.logging import log_operation, logger
from app.modules.biomarker_normalization.kb import lookup as kb_lookup
from app.modules.llm.client import ClaudeClient

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
NCBI_GENE_SEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
NCBI_GENE_SUMMARY_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
NCBI_HTTP_TIMEOUT = 6.0


class BiomarkerNormalizer:
    """Service to normalize raw biomarker inputs to standardized clinical identifiers."""

    def __init__(self) -> None:
        """Initializes the normalizer and Claude LLM client."""
        self.llm_client = ClaudeClient()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def normalize(self, raw_input: str) -> Dict[str, Any]:
        """Normalizes a single raw biomarker string.

        Applies the KB ➔ NCBI ➔ LLM cascade and returns a result dict
        compatible with ``BiomarkerNormalizeResponseItem``.

        Args:
            raw_input: Raw biomarker string (e.g. 'EGFR L858R', 'Her2/neu').

        Returns:
            A dictionary with normalized biomarker fields.
        """
        start_time = time.time()
        cleaned = raw_input.strip()

        if not cleaned:
            return self._not_found(raw_input, "Empty input string.")

        # Tier 1: Static KB
        kb_result = kb_lookup(cleaned)
        if kb_result:
            duration_ms = int((time.time() - start_time) * 1000)
            log_operation(
                module="biomarker_normalization",
                input_summary=cleaned,
                output_summary=f"symbol={kb_result['standard_gene_symbol']} (KB)",
                duration_ms=duration_ms,
                message="Biomarker normalized via internal KB",
            )
            return {
                "raw_input": raw_input,
                "standard_gene_symbol": kb_result["standard_gene_symbol"],
                "clinical_alias": kb_result.get("clinical_alias"),
                "alteration_type": kb_result.get("alteration_types", [None])[0],
                "standard_variant": None,
                "synonyms_for_search": kb_result.get("synonyms_for_search"),
                "source": "internal_kb",
                "confidence": 1.0,
                "requires_clinician_review": False,
                "review_reason": None,
            }

        # Tier 2: NCBI Gene API
        try:
            ncbi_result = await self._query_ncbi_gene(cleaned)
            if ncbi_result:
                duration_ms = int((time.time() - start_time) * 1000)
                log_operation(
                    module="biomarker_normalization",
                    input_summary=cleaned,
                    output_summary=f"symbol={ncbi_result['standard_gene_symbol']} (NCBI)",
                    duration_ms=duration_ms,
                    message="Biomarker normalized via NCBI Gene API",
                )
                return {
                    "raw_input": raw_input,
                    "standard_gene_symbol": ncbi_result["standard_gene_symbol"],
                    "clinical_alias": ncbi_result.get("clinical_alias"),
                    "alteration_type": None,
                    "standard_variant": None,
                    "synonyms_for_search": ncbi_result.get("synonyms_for_search"),
                    "source": "ncbi_gene",
                    "confidence": 0.85,
                    "requires_clinician_review": False,
                    "review_reason": None,
                }
        except Exception as e:
            logger.error(f"NCBI Gene API error for '{cleaned}': {e}")

        # Tier 3: Claude LLM fallback
        try:
            llm_result = await self.llm_client.get_standard_gene_symbol(cleaned)
            if llm_result and llm_result.get("standard_gene_symbol"):
                duration_ms = int((time.time() - start_time) * 1000)
                log_operation(
                    module="biomarker_normalization",
                    input_summary=cleaned,
                    output_summary=f"symbol={llm_result['standard_gene_symbol']} (LLM)",
                    duration_ms=duration_ms,
                    message="Biomarker normalized via Claude LLM fallback",
                )
                return {
                    "raw_input": raw_input,
                    "standard_gene_symbol": llm_result.get("standard_gene_symbol"),
                    "clinical_alias": llm_result.get("clinical_alias"),
                    "alteration_type": llm_result.get("alteration_type"),
                    "standard_variant": llm_result.get("standard_variant"),
                    "synonyms_for_search": None,
                    "source": "llm_fallback",
                    "confidence": 0.65,
                    "requires_clinician_review": True,
                    "review_reason": "LLM-inferred result — manual verification required.",
                }
        except Exception as e:
            logger.error(f"LLM fallback error for biomarker '{cleaned}': {e}")

        # Tier 4: Not found
        duration_ms = int((time.time() - start_time) * 1000)
        log_operation(
            module="biomarker_normalization",
            input_summary=cleaned,
            output_summary="symbol=None (Not Found)",
            duration_ms=duration_ms,
            message="Failed to normalize biomarker",
        )
        return self._not_found(raw_input, "No match found in KB, NCBI, or LLM.")

    async def normalize_batch(self, raw_inputs: List[str]) -> List[Dict[str, Any]]:
        """Normalizes multiple biomarker strings concurrently.

        Args:
            raw_inputs: List of raw biomarker strings.

        Returns:
            A list of normalized result dicts in the same order as input.
        """
        tasks = [self.normalize(raw_input) for raw_input in raw_inputs]
        return await asyncio.gather(*tasks)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    async def _query_ncbi_gene(self, term: str) -> Optional[Dict[str, Any]]:
        """Queries NCBI Entrez Gene to resolve a gene symbol or alias.

        Performs a two-step query:
          1. ``esearch`` to obtain GeneID(s) for the search term.
          2. ``esummary`` to fetch the official symbol and description.

        Only returns a result when exactly one gene ID is found to avoid
        ambiguous mappings.

        Args:
            term: The raw search term (gene symbol, alias, etc.).

        Returns:
            A dict with ``standard_gene_symbol``, ``clinical_alias``,
            ``synonyms_for_search``, or None if not resolved.
        """
        search_params = {
            "db": "gene",
            "term": f"{term}[Gene Name] AND Homo sapiens[Organism]",
            "retmax": 3,
            "retmode": "json",
        }

        async with httpx.AsyncClient(timeout=NCBI_HTTP_TIMEOUT) as client:
            search_resp = await client.get(NCBI_GENE_SEARCH_URL, params=search_params)
            if search_resp.status_code != 200:
                return None

            search_data = search_resp.json()
            id_list: List[str] = search_data.get("esearchresult", {}).get("idlist", [])

            # Require an unambiguous single match
            if not id_list or len(id_list) > 1:
                return None

            gene_id = id_list[0]
            summary_params = {
                "db": "gene",
                "id": gene_id,
                "retmode": "json",
            }
            summary_resp = await client.get(NCBI_GENE_SUMMARY_URL, params=summary_params)
            if summary_resp.status_code != 200:
                return None

            summary_data = summary_resp.json()
            uid_result = summary_data.get("result", {}).get(gene_id, {})

            official_symbol: str = uid_result.get("name", "")
            description: str = uid_result.get("description", "")
            other_aliases: str = uid_result.get("otheraliases", "")

            if not official_symbol:
                return None

            synonyms = [s.strip() for s in other_aliases.split(",") if s.strip()]
            return {
                "standard_gene_symbol": official_symbol,
                "clinical_alias": official_symbol,
                "synonyms_for_search": synonyms or [description],
            }

    @staticmethod
    def _not_found(raw_input: str, reason: str) -> Dict[str, Any]:
        """Constructs a standardized 'not_found' result dict.

        Args:
            raw_input: The original input string.
            reason: Human-readable explanation for the failure.

        Returns:
            A dict representing a failed normalization result.
        """
        return {
            "raw_input": raw_input,
            "standard_gene_symbol": None,
            "clinical_alias": None,
            "alteration_type": None,
            "standard_variant": None,
            "synonyms_for_search": None,
            "source": "not_found",
            "confidence": 0.0,
            "requires_clinician_review": True,
            "review_reason": reason,
        }


# Module-level singleton for use in API endpoints
normalizer = BiomarkerNormalizer()
