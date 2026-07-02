"""PubMed literature search module.

Provides a two-component pipeline:
  - ``PubMedClient``: Queries NCBI E-utilities (ESearch + EFetch) to retrieve
    article metadata and abstracts.
  - ``LiteratureSummarizer``: Enriches raw article metadata with LLM-generated
    Korean summaries and clinical relevance scores.
"""
