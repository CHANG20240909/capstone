"""Large Language Model API Client.

Interfaces with OpenAI (GPT-4o-mini) and Claude fallbacks for patient report synthesis and translation tasks.
"""

import json
from typing import Optional, Any, Dict
import httpx
from app.core.config import settings
from app.core.logging import logger


class OpenAIClient:
    """Async client for OpenAI's Chat Completions API, acting as the primary LLM client."""

    def __init__(self) -> None:
        """Initializes the OpenAI API client with credentials from settings."""
        self.api_key = settings.OPENAI_API_KEY
        self.url = "https://api.openai.com/v1/chat/completions"
        # We default to gpt-4o for optimal translation, biomarker and trial reasoning.
        self.model = "gpt-4o"

    async def _post_request(self, prompt: str, system_prompt: Optional[str] = None, max_tokens: int = 500) -> Optional[dict]:
        """Helper method to send a chat completion request in JSON mode to OpenAI."""
        if not self.api_key:
            logger.warning("OPENAI_API_KEY is not configured. Skipping LLM query.")
            return None

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        body = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"}
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(self.url, headers=headers, json=body)
                if response.status_code != 200:
                    logger.error(f"OpenAI API failed with status {response.status_code}: {response.text}")
                    return None

                resp_json = response.json()
                content_text = resp_json["choices"][0]["message"]["content"].strip()
                return json.loads(content_text)
        except Exception as e:
            logger.error(f"Error querying OpenAI API: {str(e)}")
            return None

    async def get_generic_name(self, brand_name: str) -> Optional[str]:
        """Queries OpenAI to extract the generic name for a given oncology brand name."""
        prompt = (
            f"Identify the single standard international non-proprietary name (generic name, active ingredient) "
            f"for the oncology drug brand or term: '{brand_name}'.\n"
            f"Response format must be a raw JSON object with keys:\n"
            f"  'generic_name' (string or null if not found),\n"
            f"  'brand_name' (string)."
        )
        system_prompt = "You are a clinical pharmacology expert. You must respond with a raw JSON object only."
        data = await self._post_request(prompt, system_prompt=system_prompt, max_tokens=150)
        if data:
            return data.get("generic_name")
        return None

    async def get_standard_gene_symbol(self, raw_biomarker: str) -> Optional[Dict[str, Any]]:
        """Queries OpenAI to normalize a raw biomarker string to a standard gene symbol."""
        prompt = (
            f"Normalize the following oncology biomarker input to standard nomenclature: '{raw_biomarker}'.\n"
            f"Response format must be a raw JSON object with exactly these keys:\n"
            f"  'standard_gene_symbol': HGNC-approved gene symbol (string or null),\n"
            f"  'clinical_alias': common clinical abbreviation (string or null),\n"
            f"  'alteration_type': one of mutation|amplification|deletion|fusion|overexpression"
            f"|exon14_skip|expression_score|microsatellite_instability|tumor_mutational_burden|unknown (string),\n"
            f"  'standard_variant': HGVS protein notation if applicable (string or null)."
        )
        system_prompt = "You are a clinical genomics expert. You must respond with a raw JSON object only."
        return await self._post_request(prompt, system_prompt=system_prompt, max_tokens=200)

    async def summarize_article(
        self,
        title: str,
        abstract: str,
        gene_symbol: str,
        drug_name: str,
    ) -> Optional[Dict[str, Any]]:
        """Generates a Korean clinical summary and relevance score for a PubMed article."""
        prompt = (
            f"Analyze the following PubMed article under the context: gene='{gene_symbol}', drug='{drug_name}'.\n\n"
            f"Article Title: {title}\n\n"
            f"Abstract:\n{abstract}\n\n"
            f"Response format must be a raw JSON object with exactly these two keys:\n"
            f"  'korean_summary': A concise 3-4 sentence Korean summary of the clinical findings. "
            f"You MUST extract and explicitly include clinical efficacy metrics if they are available in the abstract, "
            f"specifically Overall Survival (OS, 전체 생존기간), Progression-Free Survival (PFS, 무진행 생존기간), "
            f"and Objective Response Rate (ORR, 객관적 반응률/치료반응율) in plain Korean (e.g., '전체 생존기간 24개월', '반응률 45%'). "
            f"Use natural Korean medical language suitable for clinician review.\n"
            f"  'relevance_score': A float from 0.0 to 1.0 indicating how directly relevant "
            f"this article is to the clinical context of {gene_symbol} and {drug_name} "
            f"(1.0 = highly relevant clinical trial or meta-analysis, 0.0 = not relevant)."
        )
        system_prompt = "You are a clinical oncologist reviewing a PubMed article for a Korean patient. Respond with a raw JSON object only."
        data = await self._post_request(prompt, system_prompt=system_prompt, max_tokens=400)
        if data:
            try:
                score = float(data.get("relevance_score", 0.0))
                data["relevance_score"] = max(0.0, min(1.0, score))
            except Exception:
                data["relevance_score"] = 0.0
            return data
        return None

    async def parse_fda_label(
        self,
        drug_name: str,
        indications: Optional[str],
        dosage: Optional[str],
        warnings: Optional[str],
        adverse_reactions: Optional[str],
    ) -> Optional[Dict[str, Any]]:
        """Parses and summarizes FDA drug label sections into structured Korean text."""
        limit = 2000
        ind_clean = (indications or "")[:limit]
        dos_clean = (dosage or "")[:limit]
        war_clean = (warnings or "")[:limit]
        adv_clean = (adverse_reactions or "")[:limit]

        prompt = (
            f"Translate and summarize the following FDA Label sections for drug '{drug_name}' into clear, "
            f"natural, and patient-friendly Korean (환자와 보호자가 알기 쉽고 이해하기 편한 한국어 구어체/평이체):\n\n"
            f"1. Indications & Usage (치료 적응증):\n{ind_clean}\n\n"
            f"2. Dosage & Administration (투여 방법 및 용량):\n{dos_clean}\n\n"
            f"3. Warnings & Precautions (특별 주의사항):\n"
            f"Translate and summarize these warnings in a way that directly tells the patient what key precautions "
            f"they must follow, what severe symptoms (e.g., 발열, 호흡곤란) they should watch out for, and when to contact the hospital.\n{war_clean}\n\n"
            f"4. Adverse Reactions (예상되는 주요 부작용):\n"
            f"Summarize the most common side effects and provide patient-friendly advice on how the patient should "
            f"deal with these side effects if they occur.\n{adv_clean}\n\n"
            f"Additionally, pay close attention to any companion diagnostics, gene mutations, variants, or biomarkers "
            f"(e.g., 'EGFR mutation-positive', 'PD-L1 expression'). Extract these guidelines separately under "
            f"the key 'biomarker_guidelines' in Korean (or return null if none are found).\n\n"
            f"Response format must be a raw JSON object with exactly these keys:\n"
            f"  'indications': Concise, patient-friendly Korean summary of indications (string or null),\n"
            f"  'dosage': Concise, patient-friendly Korean summary of dosage/administration (string or null),\n"
            f"  'warnings': Patient-friendly Korean summary of warnings, precautions, and critical symptoms to watch out for (string or null),\n"
            f"  'adverse_reactions': Patient-friendly Korean summary of common side effects and basic self-care tips (string or null),\n"
            f"  'biomarker_guidelines': Specific biomarker guidance in Korean (string or null)."
        )
        system_prompt = "You are a clinical oncology expert translating and summarizing FDA drug label information. Respond with a raw JSON object only."
        return await self._post_request(prompt, system_prompt=system_prompt, max_tokens=1000)


# Export ClaudeClient as an alias to OpenAIClient for backward compatibility
ClaudeClient = OpenAIClient
