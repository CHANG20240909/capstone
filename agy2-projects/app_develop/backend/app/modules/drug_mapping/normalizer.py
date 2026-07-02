"""Drug Name Normalization Pipeline.

Defines the business logic to map branded drugs into generic ingredients using three fallback stages.
"""

import asyncio
import time
import uuid
from typing import List, Optional, Dict, Any
import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.logging import logger, log_operation
from app.modules.llm.client import ClaudeClient


class DrugNormalizer:
    """Service to normalize drug names using internal DB, RxNorm, and LLM fallback."""

    def __init__(self) -> None:
        """Initializes the normalizer and LLM client."""
        self.llm_client = ClaudeClient()
        self.rxnorm_base_url = "https://rxnav.nlm.nih.gov/REST"

    async def normalize_drug_name(self, db: AsyncSession, raw_name: str) -> Dict[str, Any]:
        """Normalizes a single drug name by checking DB, RxNorm, and LLM in sequence.

        Args:
            db: Async database session.
            raw_name: The raw input drug name.

        Returns:
            A dictionary matching the DrugNormalizeResponseItem schema.
        """
        start_time = time.time()
        cleaned_name = raw_name.strip()
        if not cleaned_name:
            return {
                "input_name": raw_name,
                "generic_name": None,
                "brand_name": None,
                "source": "not_found",
                "confidence": 0.0,
                "requires_clinician_review": True
            }

        # Step 1: Internal DB lookup (Case-insensitive via lower())
        try:
            db_query = text("""
                SELECT generic_name, brand_name, source, language
                FROM drug_name_mappings
                WHERE LOWER(input_name) = :input_name
                LIMIT 1
            """)
            result = await db.execute(db_query, {"input_name": cleaned_name.lower()})
            row = result.fetchone()
            
            if row:
                duration_ms = int((time.time() - start_time) * 1000)
                log_operation(
                    module="drug_mapping",
                    input_summary=cleaned_name,
                    output_summary=f"generic={row.generic_name} (DB)",
                    duration_ms=duration_ms,
                    message="Normalized drug name via internal DB"
                )
                return {
                    "input_name": raw_name,
                    "generic_name": row.generic_name,
                    "brand_name": row.brand_name,
                    "source": "internal_db",
                    "confidence": 1.0,
                    "requires_clinician_review": False
                }
        except Exception as e:
            logger.error(f"Error querying internal DB for drug normalization: {str(e)}")

        # Step 2: RxNorm API lookup
        try:
            rxnorm_generic = await self._query_rxnorm(cleaned_name)
            if rxnorm_generic:
                # Save the new mapping to the internal DB asynchronously for caching
                await self._save_cache(db, cleaned_name, rxnorm_generic, "rxnorm")
                
                duration_ms = int((time.time() - start_time) * 1000)
                log_operation(
                    module="drug_mapping",
                    input_summary=cleaned_name,
                    output_summary=f"generic={rxnorm_generic} (RxNorm)",
                    duration_ms=duration_ms,
                    message="Normalized drug name via RxNorm API"
                )
                return {
                    "input_name": raw_name,
                    "generic_name": rxnorm_generic,
                    "brand_name": None,
                    "source": "rxnorm",
                    "confidence": 0.9,
                    "requires_clinician_review": False
                }
        except Exception as e:
            logger.error(f"Error calling RxNorm API: {str(e)}")

        # Step 3: Claude LLM fallback
        try:
            llm_generic = await self.llm_client.get_generic_name(cleaned_name)
            if llm_generic:
                # Save to cache with llm_verified source
                await self._save_cache(db, cleaned_name, llm_generic, "llm_verified")

                duration_ms = int((time.time() - start_time) * 1000)
                log_operation(
                    module="drug_mapping",
                    input_summary=cleaned_name,
                    output_summary=f"generic={llm_generic} (LLM)",
                    duration_ms=duration_ms,
                    message="Normalized drug name via Claude LLM fallback"
                )
                return {
                    "input_name": raw_name,
                    "generic_name": llm_generic,
                    "brand_name": None,
                    "source": "llm_fallback",
                    "confidence": 0.7,
                    # Fallback requires clinician review
                    "requires_clinician_review": True
                }
        except Exception as e:
            logger.error(f"Error calling Claude LLM: {str(e)}")

        # Step 4: Final fallback (Not found)
        duration_ms = int((time.time() - start_time) * 1000)
        log_operation(
            module="drug_mapping",
            input_summary=cleaned_name,
            output_summary="generic=None (Not Found)",
            duration_ms=duration_ms,
            message="Failed to normalize drug name"
        )
        return {
            "input_name": raw_name,
            "generic_name": None,
            "brand_name": None,
            "source": "not_found",
            "confidence": 0.0,
            "requires_clinician_review": True
        }

    async def normalize_drug_names(self, db: AsyncSession, raw_names: List[str]) -> List[Dict[str, Any]]:
        """Normalizes multiple drug names concurrently.

        Args:
            db: Async database session.
            raw_names: List of drug names to normalize.

        Returns:
            A list of normalized drug name result dictionaries.
        """
        tasks = [self.normalize_drug_name(db, name) for name in raw_names]
        return await asyncio.gather(*tasks)

    async def _query_rxnorm(self, name: str) -> Optional[str]:
        """Queries the RxNorm REST API to obtain standard ingredient names.

        Args:
            name: The drug brand name or search term.

        Returns:
            The standard IN/MIN ingredient name, or None.
        """
        # Using drugs.json API which retrieves concept properties directly
        url = f"{self.rxnorm_base_url}/drugs.json"
        params = {"name": name}
        
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(url, params=params)
            if response.status_code != 200:
                return None
                
            data = response.json()
            drug_group = data.get("drugGroup", {})
            concept_groups = drug_group.get("conceptGroup", [])
            
            for group in concept_groups:
                concept_properties = group.get("conceptProperties", [])
                for prop in concept_properties:
                    # IN = Ingredient, MIN = Multi-Ingredient, PIN = Precise Ingredient
                    if prop.get("tty") in ["IN", "MIN", "PIN"]:
                        return prop.get("name")
            return None

    async def _save_cache(self, db: AsyncSession, input_name: str, generic_name: str, source: str) -> None:
        """Saves a normalized drug mapping cache to the database.

        Args:
            db: Async database session.
            input_name: The raw input name queried.
            generic_name: The standard generic name.
            source: The source ('rxnorm' or 'llm_verified').
        """
        try:
            mapping_id = uuid.uuid4()
            insert_query = text("""
                INSERT INTO drug_name_mappings (mapping_id, input_name, generic_name, source)
                VALUES (:mapping_id, :input_name, :generic_name, :source)
            """)
            await db.execute(
                insert_query,
                {
                    "mapping_id": str(mapping_id),
                    "input_name": input_name,
                    "generic_name": generic_name,
                    "source": source
                }
            )
            await db.commit()
        except Exception as e:
            await db.rollback()
            logger.warning(f"Failed to cache drug name mapping: {str(e)}")


# Export a global instance
normalizer = DrugNormalizer()
