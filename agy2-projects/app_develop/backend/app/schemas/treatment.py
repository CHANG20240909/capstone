"""Treatment and Regimen Pydantic Schemas.

Defines schemas and validators for prior, current, and active clinical drug treatments.
"""

import uuid
from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class PriorTreatmentCreate(BaseModel):
    """Pydantic schema for creating a prior treatment record."""

    drug_name: str = Field(..., min_length=1)
    generic_name: Optional[str] = None


class PriorTreatmentResponse(BaseModel):
    """Pydantic schema for returning a prior treatment record."""

    treatment_id: uuid.UUID
    profile_id: uuid.UUID
    drug_name: str
    generic_name: Optional[str]

    model_config = {
        "from_attributes": True
    }


class TreatmentDrugCreate(BaseModel):
    """Pydantic schema for inputting current treatment drugs."""

    input_name: str = Field(..., min_length=1)
    generic_name: Optional[str] = None
    brand_name: Optional[str] = None
    route: Optional[str] = None
    cycle: Optional[str] = None


class TreatmentDrugResponse(BaseModel):
    """Pydantic schema for returning current treatment drug details."""

    drug_id: uuid.UUID
    current_treatment_id: uuid.UUID
    input_name: str
    generic_name: Optional[str]
    brand_name: Optional[str]
    route: Optional[str]
    cycle: Optional[str]

    model_config = {
        "from_attributes": True
    }


class CurrentTreatmentCreate(BaseModel):
    """Pydantic schema for creating a current treatment regimen."""

    regimen_name: Optional[str] = None
    treatment_line: Optional[str] = None
    start_date: Optional[date] = None
    drugs: List[TreatmentDrugCreate] = Field(default_factory=list)


class CurrentTreatmentResponse(BaseModel):
    """Pydantic schema for returning current treatment regimen details."""

    current_treatment_id: uuid.UUID
    patient_id: uuid.UUID
    regimen_name: Optional[str]
    treatment_line: Optional[str]
    start_date: Optional[date]
    created_at: datetime
    drugs: List[TreatmentDrugResponse] = Field(default_factory=list)

    model_config = {
        "from_attributes": True
    }


class PatientTreatmentCreate(BaseModel):
    """Integrated input schema for registering both prior and current treatments."""

    prior_treatments: List[PriorTreatmentCreate] = Field(default_factory=list)
    current_treatments: List[CurrentTreatmentCreate] = Field(default_factory=list)


class PatientTreatmentResponse(BaseModel):
    """Integrated output schema containing prior and current treatment history."""

    patient_id: uuid.UUID
    prior_treatments: List[PriorTreatmentResponse] = Field(default_factory=list)
    current_treatments: List[CurrentTreatmentResponse] = Field(default_factory=list)
