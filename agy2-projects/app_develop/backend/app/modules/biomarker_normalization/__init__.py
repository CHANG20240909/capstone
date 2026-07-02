"""Biomarker normalization module.

Provides utilities to normalize raw biomarker inputs (gene symbols,
variant descriptions, protein expressions) to standardized clinical
identifiers via a three-tiered strategy:
  1. Static in-memory knowledge base (KB)
  2. NCBI Gene / MyVariant.info API lookup
  3. Claude LLM fallback
"""
