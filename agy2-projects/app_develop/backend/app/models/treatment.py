"""Treatment and Drug History Database Models.

Defines the structure and column models for prior_treatments, current_treatments, and treatment_drugs.
"""

import uuid
from datetime import date, datetime
from typing import Optional
from sqlalchemy import String, ForeignKey, DateTime, Date
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func
from app.db.session import Base


class PriorTreatment(Base):
    """Database model mapping to the 'prior_treatments' table."""

    __tablename__ = "prior_treatments"

    treatment_id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4
    )
    profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("clinical_profiles.profile_id", ondelete="CASCADE"),
        nullable=False
    )
    drug_name: Mapped[str] = mapped_column(String, nullable=False)
    generic_name: Mapped[Optional[str]] = mapped_column(String, nullable=True)


class CurrentTreatment(Base):
    """Database model mapping to the 'current_treatments' table."""

    __tablename__ = "current_treatments"

    current_treatment_id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("patients.patient_id", ondelete="CASCADE"),
        nullable=False
    )
    regimen_name: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    treatment_line: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )


class TreatmentDrug(Base):
    """Database model mapping to the 'treatment_drugs' table."""

    __tablename__ = "treatment_drugs"

    drug_id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4
    )
    current_treatment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("current_treatments.current_treatment_id", ondelete="CASCADE"),
        nullable=False
    )
    input_name: Mapped[str] = mapped_column(String, nullable=False)
    generic_name: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    brand_name: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    route: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    cycle: Mapped[Optional[str]] = mapped_column(String, nullable=True)
