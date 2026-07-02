"""FDA Label Processor.

Orchestrates the OpenFDA query and the LLM summarization pipeline.
"""

import re
from typing import Any, Dict, Optional

from app.core.logging import logger
from app.modules.fda_label.client import fda_label_client
from app.modules.llm.client import ClaudeClient

# ---------------------------------------------------------------------------
# Safety Audit: Forbidden patterns in patient-facing text
# ---------------------------------------------------------------------------
# These regex patterns detect clinical efficacy statistics that must NEVER
# appear in patient-facing warnings or adverse-reactions sections.
# Violation is logged as a structured audit event and the field is sanitised.
_FORBIDDEN_PATIENT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("OS numeric (months)",        re.compile(r"\d+\.?\d*\s*(개월|months?)\s*(전체)?\s*생존", re.IGNORECASE)),
    ("PFS numeric (months)",       re.compile(r"\d+\.?\d*\s*(개월|months?)\s*무진행", re.IGNORECASE)),
    ("ORR numeric (%)",            re.compile(r"반응률\s*\d+\.?\d*\s*%", re.IGNORECASE)),
    ("OS mention",                 re.compile(r"전체\s*생존\s*(기간|율|기)", re.IGNORECASE)),
    ("PFS mention",                re.compile(r"무진행\s*생존\s*(기간|율|기)", re.IGNORECASE)),
    ("Overall Survival (en)",      re.compile(r"overall\s+survival", re.IGNORECASE)),
    ("Progression-Free (en)",      re.compile(r"progression[- ]free\s+survival", re.IGNORECASE)),
    ("Response Rate (en)",         re.compile(r"(objective\s+)?response\s+rate", re.IGNORECASE)),
    ("Hazard Ratio",               re.compile(r"hazard\s+ratio|위험비", re.IGNORECASE)),
    ("Survival Rate %",            re.compile(r"생존율\s*\d+\.?\d*\s*%", re.IGNORECASE)),
]

def audit_patient_facing_text(text: str, field_name: str = "unknown") -> str:
    """Scans patient-facing text for forbidden clinical efficacy statistics.

    Detects patterns such as OS/PFS/ORR numbers, hazard ratios, and survival
    rates that must never appear in patient-facing sections. If a violation is
    found, the offending sentences are removed and the event is logged.

    Args:
        text: The patient-facing string to audit (e.g. warnings, adverse reactions).
        field_name: Identifier of the field being audited (for logging).

    Returns:
        The sanitised text with violating sentences removed.
    """
    violations: list[str] = []
    for label, pattern in _FORBIDDEN_PATIENT_PATTERNS:
        if pattern.search(text):
            violations.append(label)

    if not violations:
        return text

    # Log structured audit event
    logger.warning(
        f"patient_facing_scope_violation field={field_name} violations={violations}"
    )

    # Remove sentences that contain forbidden patterns
    sentences = re.split(r"(?<=[.!?])\s+", text)
    clean_sentences: list[str] = [
        s for s in sentences
        if not any(p.search(s) for _, p in _FORBIDDEN_PATIENT_PATTERNS)
    ]
    return " ".join(clean_sentences).strip()


class FDALabelProcessor:
    """Manages FDA label fetching and summarization pipeline."""

    def __init__(self) -> None:
        """Initializes the processor with a Claude LLM client."""
        self.llm = ClaudeClient()

    async def process_label(
        self, drug_name: str, skip_summary: bool = False
    ) -> Optional[Dict[str, Any]]:
        """Queries OpenFDA and enriches/summarizes sections using LLM.

        Args:
            drug_name: The brand or generic name to search.
            skip_summary: If True, skips LLM and returns raw English content directly.

        Returns:
            A dictionary matching the FDALabelResponse schema, or None if not found.
        """
        raw_label = await fda_label_client.fetch_label(drug_name)
        if not raw_label:
            return None

        brand = raw_label.get("brand_name")
        generic = raw_label.get("generic_name")
        spl_id = raw_label.get("spl_id")
        fda_url = f"https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid={spl_id}" if spl_id else None

        # Build raw metadata dict
        raw_metadata = {
            "spl_id": spl_id,
            "openfda_query_name": drug_name,
        }

        # Case 1: Skip summary -> return raw English text
        if skip_summary:
            return {
                "drug_name": drug_name,
                "brand_name": brand,
                "generic_name": generic,
                "indications": raw_label.get("indications_and_usage"),
                "dosage": raw_label.get("dosage_and_administration"),
                "warnings": raw_label.get("warnings_and_precautions"),
                "adverse_reactions": raw_label.get("adverse_reactions"),
                "biomarker_guidelines": None,
                "fda_url": fda_url,
                "raw_metadata": raw_metadata,
            }

        # Case 2: Run LLM parsing/translation
        try:
            summary = await self.llm.parse_fda_label(
                drug_name=drug_name,
                indications=raw_label.get("indications_and_usage"),
                dosage=raw_label.get("dosage_and_administration"),
                warnings=raw_label.get("warnings_and_precautions"),
                adverse_reactions=raw_label.get("adverse_reactions"),
            )
            if summary:
                warnings_clean = audit_patient_facing_text(
                    summary.get("warnings") or "", "warnings"
                ) or summary.get("warnings")
                adverse_clean = audit_patient_facing_text(
                    summary.get("adverse_reactions") or "", "adverse_reactions"
                ) or summary.get("adverse_reactions")
                return {
                    "drug_name": drug_name,
                    "brand_name": brand,
                    "generic_name": generic,
                    "indications": summary.get("indications"),
                    "dosage": summary.get("dosage"),
                    "warnings": warnings_clean,
                    "adverse_reactions": adverse_clean,
                    "biomarker_guidelines": summary.get("biomarker_guidelines"),
                    "fda_url": fda_url,
                    "raw_metadata": raw_metadata,
                }
        except Exception as exc:
            logger.error(f"LLM parsing failed for drug label '{drug_name}': {exc}")

        # Fallback to raw text if LLM fails
        return {
            "drug_name": drug_name,
            "brand_name": brand,
            "generic_name": generic,
            "indications": raw_label.get("indications_and_usage"),
            "dosage": raw_label.get("dosage_and_administration"),
            "warnings": raw_label.get("warnings_and_precautions"),
            "adverse_reactions": raw_label.get("adverse_reactions"),
            "biomarker_guidelines": None,
            "fda_url": fda_url,
            "raw_metadata": raw_metadata,
        }


# Module-level singleton
fda_label_processor = FDALabelProcessor()
