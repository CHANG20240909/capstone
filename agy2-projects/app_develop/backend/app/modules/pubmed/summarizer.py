"""LLM-based literature summarizer for PubMed articles.

Enriches raw article metadata (from PubMedClient) with:
  - ``korean_summary``: 2-3 sentence Korean clinical summary
  - ``relevance_score``: float 0.0–1.0 clinical relevance score

All articles are processed concurrently with ``asyncio.gather``.
"""

import asyncio
from typing import Any, Dict, List

from app.core.logging import logger
from app.modules.llm.client import ClaudeClient


class LiteratureSummarizer:
    """Enriches article metadata with LLM-generated Korean summaries."""

    def __init__(self) -> None:
        """Initialises the summarizer with a Claude LLM client."""
        self.llm = ClaudeClient()

    async def enrich(
        self,
        articles: List[Dict[str, Any]],
        gene_symbol: str,
        drug_name: str,
    ) -> List[Dict[str, Any]]:
        """Adds ``korean_summary`` and ``relevance_score`` to each article dict.

        Articles without an abstract are skipped (fields remain None).
        All eligible articles are processed concurrently.

        Args:
            articles: List of article metadata dicts from PubMedClient.
            gene_symbol: Gene symbol for clinical context.
            drug_name: Drug name for clinical context.

        Returns:
            The same list with ``korean_summary`` and ``relevance_score`` filled in
            where possible.
        """
        tasks = [
            self._summarize_one(article, gene_symbol, drug_name)
            for article in articles
        ]
        return await asyncio.gather(*tasks)

    async def _summarize_one(
        self,
        article: Dict[str, Any],
        gene_symbol: str,
        drug_name: str,
    ) -> Dict[str, Any]:
        """Enriches a single article dict with LLM summary fields.

        Args:
            article: Article metadata dict (mutated in-place and returned).
            gene_symbol: Gene symbol for the LLM prompt context.
            drug_name: Drug name for the LLM prompt context.

        Returns:
            The article dict with ``korean_summary`` and ``relevance_score`` set.
        """
        abstract = article.get("abstract")
        title = article.get("title", "")

        if not abstract:
            # No content to summarize
            return article

        try:
            result = await self.llm.summarize_article(
                title=title,
                abstract=abstract,
                gene_symbol=gene_symbol,
                drug_name=drug_name,
            )
            if result:
                article["korean_summary"] = result.get("korean_summary")
                article["relevance_score"] = result.get("relevance_score")
        except Exception as exc:
            logger.warning(
                f"LLM summarization failed for PMID={article.get('pmid', '?')}: {exc}"
            )

        return article


# Module-level singleton
summarizer = LiteratureSummarizer()
