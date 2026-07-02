"""FastAPI router for FDA label endpoints.

Provides ``POST /api/fda/label`` to fetch and parse official drug inserts.
"""

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import verify_clinician_role
from app.modules.fda_label.processor import fda_label_processor
from app.schemas.fda import FDALabelRequest, FDALabelResponse

router = APIRouter(prefix="/api/fda", tags=["fda"])


@router.post(
    "/label",
    response_model=FDALabelResponse,
    dependencies=[Depends(verify_clinician_role)],
    summary="Fetch and summarize FDA drug label details",
)
async def get_fda_label(
    payload: FDALabelRequest,
) -> FDALabelResponse:
    """Queries OpenFDA for drug label details and returns summarized insights in Korean.

    Extracts indications, dosage, warnings, adverse reactions, and specific
    biomarker usage instructions.

    Args:
        payload: Request payload containing the drug name and formatting options.

    Returns:
        Structured FDA label response.

    Raises:
        HTTPException 404: If the drug is not found in OpenFDA databases.
    """
    drug_name = payload.drug_name.strip()
    result = await fda_label_processor.process_label(
        drug_name=drug_name,
        skip_summary=payload.skip_summary,
    )

    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"FDA drug label not found for: '{drug_name}'",
        )

    return FDALabelResponse(**result)
