"""SQLAlchemy model for the PubMed search result cache table.

Results are cached for 24 hours keyed by a SHA-256 hash of the
normalized query parameters, avoiding redundant API calls.
"""

import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.db.session import Base


class PubMedCache(Base):
    """Database model mapping to the 'pubmed_cache' table."""

    __tablename__ = "pubmed_cache"

    cache_id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )
    query_key: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="SHA-256 hex digest of the normalized search parameters.",
    )
    results_json: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        comment="Cached list of ArticleSummary dicts.",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Cache expiry timestamp (created_at + 24 hours).",
    )
