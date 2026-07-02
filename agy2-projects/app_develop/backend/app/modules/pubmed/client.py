"""PubMed E-utilities client for article search and retrieval.

Uses NCBI ESearch to obtain PubMed IDs and EFetch (XML) to retrieve
full article metadata including titles, authors, journals, and abstracts.

API rate limits (unauthenticated / authenticated):
  - No key : 3 requests/second
  - With NCBI_API_KEY: 10 requests/second
"""

import re
import time
from typing import Any, Dict, List, Optional
from xml.etree import ElementTree as ET

import httpx

from app.core.config import settings
from app.core.logging import log_operation, logger

# ---------------------------------------------------------------------------
# NCBI endpoint constants
# ---------------------------------------------------------------------------
ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
EFETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
PUBMED_ARTICLE_URL = "https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
HTTP_TIMEOUT = 10.0


class PubMedClient:
    """Async client for NCBI PubMed E-utilities (ESearch + EFetch)."""

    def __init__(self) -> None:
        """Initialises the client; attaches the NCBI API key when available."""
        self.api_key: Optional[str] = settings.NCBI_API_KEY

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def build_query(self, gene_symbol: str, drug_name: str) -> str:
        """Constructs an optimised PubMed boolean query string.

        The query targets MeSH terms and text words to maximise recall
        for clinically relevant oncology literature.

        Args:
            gene_symbol: HGNC-approved gene symbol (e.g. 'EGFR').
            drug_name: Standard generic drug name (e.g. 'Osimertinib').

        Returns:
            A PubMed query string suitable for the ESearch ``term`` parameter.
        """
        # Combine gene and drug with clinical relevance filters
        query = (
            f"({gene_symbol}[Title/Abstract] OR {gene_symbol}[MeSH Terms]) "
            f"AND ({drug_name}[Title/Abstract] OR {drug_name}[MeSH Terms]) "
            f"AND (clinical trial[pt] OR review[pt] OR journal article[pt]) "
            f"AND humans[MeSH Terms]"
        )
        return query

    async def search(self, gene_symbol: str, drug_name: str, max_results: int = 5) -> Dict[str, Any]:
        """Runs ESearch and returns PMID list plus total hit count.

        Args:
            gene_symbol: HGNC gene symbol.
            drug_name: Drug generic name.
            max_results: Maximum number of PMIDs to retrieve.

        Returns:
            A dict with keys ``query`` (str), ``total_found`` (int),
            and ``pmids`` (List[str]).
        """
        query = self.build_query(gene_symbol, drug_name)
        params: Dict[str, Any] = {
            "db": "pubmed",
            "term": query,
            "retmax": max_results,
            "retmode": "json",
            "sort": "relevance",
        }
        if self.api_key and self.api_key != "mock_key":
            params["api_key"] = self.api_key

        start = time.time()
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
            response = await client.get(ESEARCH_URL, params=params)
            response.raise_for_status()
            data = response.json()

        esearch = data.get("esearchresult", {})
        pmids: List[str] = esearch.get("idlist", [])
        total_found: int = int(esearch.get("count", 0))

        log_operation(
            module="pubmed",
            input_summary=f"gene={gene_symbol}, drug={drug_name}",
            output_summary=f"total_found={total_found}, pmids_fetched={len(pmids)}",
            duration_ms=int((time.time() - start) * 1000),
            message="PubMed ESearch completed",
        )
        return {"query": query, "total_found": total_found, "pmids": pmids}

    async def fetch_abstracts(self, pmids: List[str]) -> List[Dict[str, Any]]:
        """Fetches article metadata and abstracts for a list of PMIDs via EFetch.

        Args:
            pmids: List of PubMed IDs to fetch.

        Returns:
            A list of article metadata dicts, each compatible with the
            ``ArticleSummary`` schema (without korean_summary/relevance_score).
        """
        if not pmids:
            return []

        params: Dict[str, Any] = {
            "db": "pubmed",
            "id": ",".join(pmids),
            "rettype": "abstract",
            "retmode": "xml",
        }
        if self.api_key and self.api_key != "mock_key":
            params["api_key"] = self.api_key

        start = time.time()
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
            response = await client.get(EFETCH_URL, params=params)
            response.raise_for_status()
            xml_content = response.text

        articles = self._parse_efetch_xml(xml_content)

        log_operation(
            module="pubmed",
            input_summary=f"pmids={pmids[:3]}{'...' if len(pmids) > 3 else ''}",
            output_summary=f"articles_parsed={len(articles)}",
            duration_ms=int((time.time() - start) * 1000),
            message="PubMed EFetch completed",
        )
        return articles

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _parse_efetch_xml(self, xml_content: str) -> List[Dict[str, Any]]:
        """Parses PubMed EFetch XML response into article metadata dicts.

        Args:
            xml_content: Raw XML string returned by EFetch.

        Returns:
            A list of article dicts with keys: pmid, title, authors, journal,
            pub_date, abstract, pubmed_url.
        """
        articles: List[Dict[str, Any]] = []
        try:
            root = ET.fromstring(xml_content)
        except ET.ParseError as exc:
            logger.error(f"Failed to parse EFetch XML: {exc}")
            return articles

        for article_node in root.findall(".//PubmedArticle"):
            try:
                articles.append(self._extract_article(article_node))
            except Exception as exc:
                logger.warning(f"Skipping malformed PubmedArticle node: {exc}")

        return articles

    def _extract_article(self, node: ET.Element) -> Dict[str, Any]:
        """Extracts fields from a single <PubmedArticle> XML element.

        Args:
            node: The <PubmedArticle> ElementTree element.

        Returns:
            A dict with article metadata fields.
        """
        medline = node.find("MedlineCitation")
        article = medline.find("Article") if medline is not None else None  # type: ignore[union-attr]

        # PMID
        pmid_node = medline.find("PMID") if medline is not None else None
        pmid = pmid_node.text.strip() if pmid_node is not None and pmid_node.text else ""

        # Title
        title_node = article.find("ArticleTitle") if article is not None else None
        title = self._element_text(title_node)

        # Authors
        authors: List[str] = []
        author_list = article.find("AuthorList") if article is not None else None
        if author_list is not None:
            for author in author_list.findall("Author"):
                last = author.findtext("LastName", default="")
                initials = author.findtext("Initials", default="")
                name = f"{last} {initials}".strip()
                if name:
                    authors.append(name)

        # Journal
        journal_node = article.find("Journal") if article is not None else None
        journal = ""
        if journal_node is not None:
            journal = journal_node.findtext("Title", default="") or journal_node.findtext(
                "ISOAbbreviation", default=""
            )

        # Publication date
        pub_date = self._extract_pub_date(article)

        # Abstract
        abstract_parts: List[str] = []
        abstract_node = article.find("Abstract") if article is not None else None
        if abstract_node is not None:
            for text_node in abstract_node.findall("AbstractText"):
                label = text_node.get("Label", "")
                text = self._element_text(text_node)
                if label:
                    abstract_parts.append(f"{label}: {text}")
                elif text:
                    abstract_parts.append(text)
        abstract = " ".join(abstract_parts) if abstract_parts else None

        return {
            "pmid": pmid,
            "title": title,
            "authors": authors,
            "journal": journal or None,
            "pub_date": pub_date,
            "abstract": abstract,
            "korean_summary": None,
            "relevance_score": None,
            "pubmed_url": PUBMED_ARTICLE_URL.format(pmid=pmid),
        }

    @staticmethod
    def _extract_pub_date(article: Optional[ET.Element]) -> Optional[str]:
        """Extracts a normalized publication date from an article node.

        Args:
            article: The <Article> element.

        Returns:
            A date string in 'YYYY' or 'YYYY-MM' format, or None.
        """
        if article is None:
            return None
        journal = article.find("Journal")
        if journal is None:
            return None
        issue = journal.find("JournalIssue")
        if issue is None:
            return None
        pub_date_node = issue.find("PubDate")
        if pub_date_node is None:
            return None

        year = pub_date_node.findtext("Year", default="")
        month = pub_date_node.findtext("Month", default="")
        medline_date = pub_date_node.findtext("MedlineDate", default="")

        if year and month:
            return f"{year}-{month}"
        if year:
            return year
        # MedlineDate fallback: extract 4-digit year
        match = re.search(r"\b(\d{4})\b", medline_date)
        return match.group(1) if match else None

    @staticmethod
    def _element_text(element: Optional[ET.Element]) -> str:
        """Extracts all inner text from an element, including child elements.

        Args:
            element: An ElementTree element, or None.

        Returns:
            Concatenated text content with whitespace normalised.
        """
        if element is None:
            return ""
        return " ".join((element.itertext())).strip()


# Module-level singleton
pubmed_client = PubMedClient()
