"""Patient and Clinical Profile Pydantic Schemas.

Defines validations and data transfer models for patient records and profiles.
"""

import uuid
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, EmailStr, Field


class PatientCreate(BaseModel):
    """Pydantic schema for creating a new Patient."""

    name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    age: int = Field(..., ge=0, le=150)
    sex: str = Field(..., description="Must be 'male', 'female', or 'other'")


class PatientResponse(BaseModel):
    """Pydantic schema for returning Patient details."""

    patient_id: uuid.UUID
    name: str
    email: str
    age: int
    sex: str
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }


class BiomarkerCreate(BaseModel):
    """Pydantic schema for inputting biomarker data."""

    raw_input: str = Field(..., min_length=1)
    standard_gene_symbol: Optional[str] = None
    clinical_alias: Optional[str] = None
    alteration_type: Optional[str] = None
    standard_variant: Optional[str] = None
    synonyms_for_search: Optional[List[str]] = None
    confidence: Optional[float] = None
    requires_clinician_review: bool = False
    review_reason: Optional[str] = None


class BiomarkerResponse(BaseModel):
    """Pydantic schema for returning biomarker details."""

    biomarker_id: uuid.UUID
    profile_id: uuid.UUID
    raw_input: str
    standard_gene_symbol: Optional[str]
    clinical_alias: Optional[str]
    alteration_type: Optional[str]
    standard_variant: Optional[str]
    synonyms_for_search: Optional[List[str]]
    confidence: Optional[float]
    requires_clinician_review: bool
    review_reason: Optional[str]

    model_config = {
        "from_attributes": True
    }


class ClinicalProfileCreate(BaseModel):
    """Pydantic schema for registering a clinical profile along with biomarkers."""

    cancer_type: str = Field(..., min_length=1)
    stage: str = Field(..., min_length=1)
    treatment_intent: str = Field(..., min_length=1)
    biomarkers: List[BiomarkerCreate] = Field(default_factory=list)


class ClinicalProfileResponse(BaseModel):
    """Pydantic schema for returning clinical profile details."""

    profile_id: uuid.UUID
    patient_id: uuid.UUID
    cancer_type: str
    stage: str
    treatment_intent: str
    created_at: datetime
    biomarkers: List[BiomarkerResponse] = Field(default_factory=list)

    model_config = {
        "from_attributes": True
    }
