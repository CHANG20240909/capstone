"""Drug Normalization Pydantic Schemas.

Defines the structure for request and response items within the drug normalization pipeline.
"""

from typing import List, Optional
from pydantic import BaseModel, Field


class DrugNormalizeRequest(BaseModel):
    """Pydantic schema for requesting drug name normalization."""

    drug_names: List[str] = Field(
        ...,
        min_length=1,
        description="List of drug names to normalize"
    )


class DrugNormalizeResponseItem(BaseModel):
    """Pydantic schema representing a single normalized drug result."""

    input_name: str
    generic_name: Optional[str] = None
    brand_name: Optional[str] = None
    source: str = Field(..., description="Source of normalization: internal_db, rxnorm, llm, or not_found")
    confidence: float = Field(..., ge=0.0, le=1.0)
    requires_clinician_review: bool = False

    model_config = {
        "from_attributes": True
    }
