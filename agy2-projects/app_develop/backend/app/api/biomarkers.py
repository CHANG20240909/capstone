"""FastAPI router for biomarker normalization endpoints.

Provides ``POST /api/biomarkers/normalize`` for batch normalization of
raw biomarker strings to standardized clinical identifiers.
"""

from fastapi import APIRouter, Depends

from app.core.security import verify_clinician_role
from app.modules.biomarker_normalization.normalizer import normalizer
from app.schemas.biomarker import (
    BiomarkerNormalizeRequest,
    BiomarkerNormalizeResponse,
    BiomarkerNormalizeResponseItem,
)

router = APIRouter(prefix="/api/biomarkers", tags=["biomarkers"])


@router.post(
    "/normalize",
    response_model=BiomarkerNormalizeResponse,
    dependencies=[Depends(verify_clinician_role)],
    summary="Normalize raw biomarker inputs to standard gene symbols",
)
async def normalize_biomarkers(
    payload: BiomarkerNormalizeRequest,
) -> BiomarkerNormalizeResponse:
    """Normalizes a batch of raw biomarker strings to standardized clinical identifiers.

    Applies a three-tiered lookup strategy for each input:
      1. **Internal KB** – instant alias resolution from a curated knowledge base.
      2. **NCBI Gene API** – external REST lookup for unrecognized gene symbols.
      3. **Claude LLM fallback** – semantic inference; always flags for clinician review.

    Args:
        payload: Request payload containing the list of raw biomarker strings.

    Returns:
        A response with normalized results, counts, and review flags.
    """
    raw_results = await normalizer.normalize_batch(payload.biomarker_inputs)

    items = [BiomarkerNormalizeResponseItem(**r) for r in raw_results]

    normalized_count = sum(1 for i in items if i.source != "not_found")
    review_required_count = sum(1 for i in items if i.requires_clinician_review)

    return BiomarkerNormalizeResponse(
        results=items,
        total=len(items),
        normalized_count=normalized_count,
        review_required_count=review_required_count,
    )
