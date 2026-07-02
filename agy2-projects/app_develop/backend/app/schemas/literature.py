"""Pydantic schemas for the literature search API.

Defines the request/response contract for
``POST /api/literature/search``.
"""

from typing import List, Optional
from pydantic import BaseModel, Field


class LiteratureSearchRequest(BaseModel):
    """Request payload for PubMed literature search."""

    gene_symbol: str = Field(
        ...,
        description="HGNC-approved gene symbol to search (e.g. 'EGFR').",
        examples=["EGFR"],
    )
    drug_name: str = Field(
        ...,
        description="Standard generic drug name to search (e.g. 'Osimertinib').",
        examples=["Osimertinib"],
    )
    max_results: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Maximum number of articles to return (1–20).",
    )
    skip_summary: bool = Field(
        default=False,
        description="If true, skips LLM summarization and returns raw metadata only.",
    )


class ArticleSummary(BaseModel):
    """Structured summary of a single PubMed article."""

    pmid: str = Field(..., description="PubMed unique article identifier.")
    title: str = Field(..., description="Article title.")
    authors: List[str] = Field(
        default_factory=list,
        description="List of author names (LastName Initials format).",
    )
    journal: Optional[str] = Field(None, description="Journal name.")
    pub_date: Optional[str] = Field(None, description="Publication date (YYYY or YYYY-MM).")
    abstract: Optional[str] = Field(None, description="Full abstract text.")
    korean_summary: Optional[str] = Field(
        None,
        description="LLM-generated Korean clinical summary (null when skip_summary=true).",
    )
    relevance_score: Optional[float] = Field(
        None,
        ge=0.0,
        le=1.0,
        description="LLM-assessed clinical relevance score 0.0–1.0 (null when skip_summary=true).",
    )
    pubmed_url: str = Field(
        ...,
        description="Direct URL to the article on PubMed.",
    )


class LiteratureSearchResponse(BaseModel):
    """Response payload for the literature search endpoint."""

    query: str = Field(..., description="The PubMed query string that was executed.")
    total_found: int = Field(
        ..., description="Total hits returned by PubMed (may exceed max_results)."
    )
    articles: List[ArticleSummary] = Field(
        default_factory=list,
        description="List of articles up to max_results.",
    )
    cache_hit: bool = Field(
        ...,
        description="True if the result was served from the 24-hour cache.",
    )
