"""Pydantic schemas for biomarker normalization API.

These schemas define the request and response contract for
``POST /api/biomarkers/normalize``.
"""

from typing import List, Optional
from pydantic import BaseModel, Field


class BiomarkerNormalizeRequest(BaseModel):
    """Request payload for batch biomarker normalization."""

    biomarker_inputs: List[str] = Field(
        ...,
        min_length=1,
        max_length=20,
        description="List of raw biomarker strings (gene symbols, aliases, variants).",
        examples=[["EGFR L858R", "PD-L1", "Her2/neu"]],
    )


class BiomarkerNormalizeResponseItem(BaseModel):
    """Normalized result for a single biomarker input."""

    raw_input: str = Field(..., description="Original input string as received.")
    standard_gene_symbol: Optional[str] = Field(
        None, description="HGNC-approved gene symbol (e.g. EGFR, CD274)."
    )
    clinical_alias: Optional[str] = Field(
        None,
        description="Clinician-facing label (e.g. PD-L1, HER2).",
    )
    alteration_type: Optional[str] = Field(
        None,
        description="Detected alteration category (mutation, amplification, fusion, etc.).",
    )
    standard_variant: Optional[str] = Field(
        None,
        description="Standardized variant notation when applicable (e.g. p.L858R).",
    )
    synonyms_for_search: Optional[List[str]] = Field(
        None,
        description="Additional search synonyms used in literature/database queries.",
    )
    source: str = Field(
        ...,
        description="Normalization source: 'internal_kb' | 'ncbi_gene' | 'llm_fallback' | 'not_found'.",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence score of the normalization result (0.0–1.0).",
    )
    requires_clinician_review: bool = Field(
        ...,
        description="True when the result requires manual verification by a clinician.",
    )
    review_reason: Optional[str] = Field(
        None,
        description="Human-readable explanation of why clinician review is needed.",
    )


class BiomarkerNormalizeResponse(BaseModel):
    """Response payload containing normalized results for all inputs."""

    results: List[BiomarkerNormalizeResponseItem]
    total: int = Field(..., description="Total number of inputs processed.")
    normalized_count: int = Field(
        ...,
        description="Number of inputs successfully normalized (source != 'not_found').",
    )
    review_required_count: int = Field(
        ...,
        description="Number of results flagged for clinician review.",
    )
