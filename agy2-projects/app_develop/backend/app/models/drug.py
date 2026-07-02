"""Drug Name Mapping Database Model.

Defines the structure, columns, and cache mappings of the drug_name_mappings table.
"""

import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, DateTime, Index
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func
from app.db.session import Base


class DrugNameMapping(Base):
    """Database model mapping to the 'drug_name_mappings' table."""

    __tablename__ = "drug_name_mappings"

    mapping_id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4
    )
    input_name: Mapped[str] = mapped_column(String, nullable=False)
    generic_name: Mapped[str] = mapped_column(String, nullable=False)
    brand_name: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    language: Mapped[str] = mapped_column(String, default="en", server_default="en")
    source: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )


# Index on lowercased input_name for optimized case-insensitive lookups
Index(
    "idx_drug_input_name_lower",
    func.lower(DrugNameMapping.input_name)
)
