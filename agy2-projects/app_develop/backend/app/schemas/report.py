"""Report Synthesis Pydantic Schemas.

Defines schemas and request parameters for oncology report compilation.
"""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ReportRequest(BaseModel):
    """Request schema for clinical report generation."""

    patient_id: uuid.UUID = Field(..., description="The patient's unique identifier.")
    include_fda: bool = Field(default=False, description="Whether to include FDA label information.")
    skip_detailed: bool = Field(default=False, description="If True, skips detailed literature text and returns concise summary.")


class ReportResponse(BaseModel):
    """Response schema containing the fully generated clinical report details and HTML preview."""

    patient_id: uuid.UUID
    patient_name: str
    patient_age: int
    patient_sex: str
    cancer_type: Optional[str] = None
    stage: Optional[str] = None
    treatment_intent: Optional[str] = None
    biomarkers: List[Dict[str, Any]] = Field(default_factory=list)
    prior_treatments: List[Dict[str, Any]] = Field(default_factory=list)
    current_treatments: List[Dict[str, Any]] = Field(default_factory=list)
    literature_results: List[Dict[str, Any]] = Field(default_factory=list, description="Literature search results for biomarker-drug combinations.")
    fda_labels: List[Dict[str, Any]] = Field(default_factory=list, description="FDA label information for current treatment drugs.")
    html_report: Optional[str] = Field(None, description="Pre-rendered HTML format of the clinical report (Korean only).")
    generated_at: datetime

    model_config = {
        "from_attributes": True
    }
