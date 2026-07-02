"""Pydantic schemas for the FDA drug label API.

Defines the request/response contract for
``POST /api/fda/label``.
"""

from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class FDALabelRequest(BaseModel):
    """Request payload for FDA drug label search."""

    drug_name: str = Field(
        ...,
        description="The brand or generic name of the oncology drug (e.g. 'Osimertinib' or 'Tagrisso').",
        examples=["Osimertinib"],
    )
    skip_summary: bool = Field(
        default=False,
        description="If true, skips LLM summarization and returns raw OpenFDA text sections.",
    )


class FDALabelResponse(BaseModel):
    """Structured response containing parsed FDA drug label information."""

    drug_name: str = Field(..., description="The original drug name requested.")
    brand_name: Optional[str] = Field(None, description="The brand name resolved by OpenFDA.")
    generic_name: Optional[str] = Field(None, description="The generic name resolved by OpenFDA.")
    indications: Optional[str] = Field(
        None,
        description="Indications and Usage (적응증) summary in Korean.",
    )
    dosage: Optional[str] = Field(
        None,
        description="Dosage and Administration (용법 및 용량) summary in Korean.",
    )
    warnings: Optional[str] = Field(
        None,
        description="Warnings and Precautions (경고 및 주의사항) summary in Korean.",
    )
    adverse_reactions: Optional[str] = Field(
        None,
        description="Adverse Reactions / Side effects (이상반응/부작용) summary in Korean.",
    )
    biomarker_guidelines: Optional[str] = Field(
        None,
        description="Specific instructions/guidelines regarding biomarkers or genetic variants (한국어).",
    )
    fda_url: Optional[str] = Field(
        None,
        description="Link to the SPL (Structured Product Labeling) or Reference URL.",
    )
    raw_metadata: Optional[Dict[str, Any]] = Field(
        None,
        description="Raw metadata from OpenFDA containing package/ID info.",
    )
