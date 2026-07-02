"""FastAPI router for PubMed literature search endpoint.

Provides ``POST /api/literature/search`` which:
  1. Checks the 24-hour DB cache for an identical query.
  2. On cache miss: runs PubMed ESearch + EFetch, optionally enriches with
     LLM Korean summaries, stores results in cache, then returns.
  3. On cache hit: returns cached results immediately.
"""

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import log_operation, logger
from app.core.security import verify_clinician_role
from app.db.session import get_db
from app.modules.pubmed.client import pubmed_client
from app.modules.pubmed.summarizer import summarizer
from app.schemas.literature import (
    ArticleSummary,
    LiteratureSearchRequest,
    LiteratureSearchResponse,
)

router = APIRouter(prefix="/api/literature", tags=["literature"])

# Cache TTL
_CACHE_TTL_HOURS = 24


def _make_cache_key(gene_symbol: str, drug_name: str, max_results: int) -> str:
    """Generates a deterministic SHA-256 cache key from search parameters.

    Args:
        gene_symbol: Normalised gene symbol.
        drug_name: Normalised drug name.
        max_results: Requested result count (part of key to avoid stale truncation).

    Returns:
        A 64-character hex SHA-256 digest.
    """
    raw = f"{gene_symbol.lower()}|{drug_name.lower()}|{max_results}"
    return hashlib.sha256(raw.encode()).hexdigest()


async def _get_cache(db: AsyncSession, cache_key: str) -> list | None:
    """Retrieves a valid (non-expired) cached result from the DB.

    Args:
        db: Async database session.
        cache_key: SHA-256 cache key.

    Returns:
        The cached results list, or None if absent/expired.
    """
    now = datetime.now(timezone.utc)
    row = await db.execute(
        text(
            "SELECT results_json FROM pubmed_cache "
            "WHERE query_key = :key AND expires_at > :now "
            "LIMIT 1"
        ),
        {"key": cache_key, "now": now},
    )
    result = row.fetchone()
    if result is None:
        return None
    # results_json may be stored as str (SQLite) or native JSON (Postgres)
    data = result[0]
    if isinstance(data, str):
        data = json.loads(data)
    return data


async def _save_cache(
    db: AsyncSession,
    cache_key: str,
    results: list,
) -> None:
    """Persists search results to the pubmed_cache table.

    Deletes any existing entry for the same key before inserting to avoid
    duplicates (upsert-like behaviour across both SQLite and PostgreSQL).

    Args:
        db: Async database session.
        cache_key: SHA-256 cache key.
        results: List of article dicts to cache.
    """
    try:
        now = datetime.now(timezone.utc)
        expires = now + timedelta(hours=_CACHE_TTL_HOURS)
        cache_id = str(uuid.uuid4())

        # Remove stale/duplicate entry if exists
        await db.execute(
            text("DELETE FROM pubmed_cache WHERE query_key = :key"),
            {"key": cache_key},
        )
        await db.execute(
            text(
                "INSERT INTO pubmed_cache (cache_id, query_key, results_json, created_at, expires_at) "
                "VALUES (:cache_id, :key, :results, :created_at, :expires_at)"
            ),
            {
                "cache_id": cache_id,
                "key": cache_key,
                "results": json.dumps(results, ensure_ascii=False),
                "created_at": now,
                "expires_at": expires,
            },
        )
        await db.commit()
    except Exception as exc:
        await db.rollback()
        logger.warning(f"Failed to save PubMed cache entry: {exc}")


@router.post(
    "/search",
    response_model=LiteratureSearchResponse,
    dependencies=[Depends(verify_clinician_role)],
    summary="Search PubMed for oncology literature by gene and drug",
)
async def search_literature(
    payload: LiteratureSearchRequest,
    db: AsyncSession = Depends(get_db),
) -> LiteratureSearchResponse:
    """Searches PubMed for clinical literature relevant to a gene/drug combination.

    Results are cached in the database for 24 hours to reduce API costs.
    LLM summarization can be disabled with ``skip_summary=true``.

    Args:
        payload: Search parameters (gene_symbol, drug_name, max_results, skip_summary).
        db: Async database session.

    Returns:
        A structured response with article list, hit count, and cache status.

    Raises:
        HTTPException 502: When PubMed API is unreachable.
    """
    gene = payload.gene_symbol.strip()
    drug = payload.drug_name.strip()
    max_results = payload.max_results

    # --- Cache lookup ---
    cache_key = _make_cache_key(gene, drug, max_results)
    cached = await _get_cache(db, cache_key)

    if cached is not None:
        log_operation(
            module="literature",
            input_summary=f"gene={gene}, drug={drug}",
            output_summary=f"cache_hit=True, articles={len(cached)}",
            duration_ms=0,
            message="Literature search served from cache",
        )
        articles = [ArticleSummary(**a) for a in cached]
        query = pubmed_client.build_query(gene, drug)
        return LiteratureSearchResponse(
            query=query,
            total_found=len(articles),
            articles=articles,
            cache_hit=True,
        )

    # --- Live PubMed search ---
    try:
        search_result = await pubmed_client.search(gene, drug, max_results)
    except Exception as exc:
        logger.error(f"PubMed ESearch failed: {exc}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="PubMed API is temporarily unavailable. Please try again later.",
        )

    pmids = search_result["pmids"]
    query = search_result["query"]
    total_found = search_result["total_found"]

    # --- Fetch abstracts ---
    try:
        articles_raw = await pubmed_client.fetch_abstracts(pmids)
    except Exception as exc:
        logger.error(f"PubMed EFetch failed: {exc}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to retrieve article details from PubMed.",
        )

    # --- LLM enrichment (optional) ---
    if not payload.skip_summary and articles_raw:
        articles_raw = await summarizer.enrich(articles_raw, gene, drug)

    # --- Persist to cache ---
    await _save_cache(db, cache_key, articles_raw)

    articles = [ArticleSummary(**a) for a in articles_raw]

    log_operation(
        module="literature",
        input_summary=f"gene={gene}, drug={drug}",
        output_summary=f"total_found={total_found}, returned={len(articles)}, summarized={not payload.skip_summary}",
        duration_ms=0,
        message="Literature search completed",
    )

    return LiteratureSearchResponse(
        query=query,
        total_found=total_found,
        articles=articles,
        cache_hit=False,
    )
