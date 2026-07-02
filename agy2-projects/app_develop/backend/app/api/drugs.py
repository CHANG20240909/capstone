"""Drug Mapping API Router.

Exposes endpoints to normalize clinical drug names via RxNorm and DB lookups.
"""

from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.core.security import verify_clinician_role
from app.schemas.drug import DrugNormalizeRequest, DrugNormalizeResponseItem
from app.modules.drug_mapping.normalizer import normalizer

router = APIRouter(prefix="/api/drugs", tags=["drugs"])


@router.post(
    "/normalize",
    response_model=List[DrugNormalizeResponseItem],
    dependencies=[Depends(verify_clinician_role)]
)
async def normalize_drugs(
    payload: DrugNormalizeRequest,
    db: AsyncSession = Depends(get_db)
) -> List[DrugNormalizeResponseItem]:
    """Normalizes a batch of raw drug names into standard generic names.

    Args:
        payload: Request payload containing the list of drug names.
        db: Async database session.

    Returns:
        A list of normalized drug items with source and confidence indicators.
    """
    results = await normalizer.normalize_drug_names(db, payload.drug_names)
    # Cast returning objects to matching schema structures
    return [DrugNormalizeResponseItem(**item) for item in results]
