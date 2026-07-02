"""Biomarker Database Model.

Defines the structure and columns of the biomarkers table.
"""

import uuid
from typing import Optional, List
from sqlalchemy import String, ForeignKey, Boolean, Numeric, JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.db.session import Base


class Biomarker(Base):
    """Database model mapping to the 'biomarkers' table."""

    __tablename__ = "biomarkers"

    biomarker_id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4
    )
    profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("clinical_profiles.profile_id", ondelete="CASCADE"),
        nullable=False
    )
    raw_input: Mapped[str] = mapped_column(String, nullable=False)
    standard_gene_symbol: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    clinical_alias: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    alteration_type: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    standard_variant: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    synonyms_for_search: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True)
    confidence: Mapped[Optional[float]] = mapped_column(Numeric(precision=3, scale=2), nullable=True)
    requires_clinician_review: Mapped[bool] = mapped_column(Boolean, default=False)
    review_reason: Mapped[Optional[str]] = mapped_column(String, nullable=True)
