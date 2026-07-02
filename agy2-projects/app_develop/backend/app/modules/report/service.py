"""Clinical Report Generator Service.

Aggregates drug mappings, biomarkers, FDA labels, and PubMed searches into a final synthesized report.
"""

import uuid
import json
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger, log_operation
from app.core.encryption import decrypt_data
from app.modules.fda_label.processor import fda_label_processor
from app.modules.pubmed.client import pubmed_client
from app.modules.pubmed.summarizer import summarizer
from app.schemas.report import ReportRequest


class ReportGenerator:
    """Service class responsible for aggregating clinical data and generating patient reports."""

    CACHE_TTL_HOURS = 24

    def _make_cache_key(self, gene_symbol: str, drug_name: str, max_results: int) -> str:
        raw = f"{gene_symbol.lower()}|{drug_name.lower()}|{max_results}"
        return hashlib.sha256(raw.encode()).hexdigest()

    async def _get_pubmed_cache(self, db: AsyncSession, cache_key: str) -> list | None:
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
        data = result[0]
        if isinstance(data, str):
            data = json.loads(data)
        return data

    async def _save_pubmed_cache(self, db: AsyncSession, cache_key: str, results: list) -> None:
        try:
            now = datetime.now(timezone.utc)
            expires = now + timedelta(hours=self.CACHE_TTL_HOURS)
            cache_id = str(uuid.uuid4())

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
            logger.warning(f"Failed to save PubMed cache in report generator: {exc}")

    async def generate(self, db: AsyncSession, request: ReportRequest) -> Dict[str, Any]:
        """Aggregates all components and renders the unified patient clinical report."""
        patient_id = request.patient_id
        start_time = datetime.now()

        # 1. Fetch Patient
        patient_query = text("""
            SELECT patient_id, name, email, age, sex, created_at, updated_at
            FROM patients WHERE patient_id = :patient_id
        """)
        patient_result = await db.execute(patient_query, {"patient_id": str(patient_id)})
        patient_row = patient_result.fetchone()
        if not patient_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Patient not found."
            )
        # Decrypt sensitive fields; fall back gracefully for unencrypted legacy rows
        patient_name = patient_row.name
        try:
            patient_name = decrypt_data(patient_name)
        except Exception:
            pass  # row was stored before encryption was enabled

        # 2. Fetch Clinical Profile
        profile_query = text("""
            SELECT profile_id, cancer_type, stage, treatment_intent, created_at
            FROM clinical_profiles
            WHERE patient_id = :patient_id
            ORDER BY created_at DESC LIMIT 1
        """)
        profile_result = await db.execute(profile_query, {"patient_id": str(patient_id)})
        profile_row = profile_result.fetchone()

        # 3. Fetch Biomarkers
        biomarkers = []
        if profile_row:
            biomarker_query = text("""
                SELECT biomarker_id, profile_id, raw_input, standard_gene_symbol, clinical_alias,
                       alteration_type, standard_variant, synonyms_for_search, confidence,
                       requires_clinician_review, review_reason
                FROM biomarkers
                WHERE profile_id = :profile_id
            """)
            bm_result = await db.execute(biomarker_query, {"profile_id": str(profile_row.profile_id)})
            for row in bm_result.fetchall():
                syns = row.synonyms_for_search
                if isinstance(syns, str):
                    syns = json.loads(syns)
                biomarkers.append({
                    "biomarker_id": str(row.biomarker_id),
                    "profile_id": str(row.profile_id),
                    "raw_input": row.raw_input,
                    "standard_gene_symbol": row.standard_gene_symbol,
                    "clinical_alias": row.clinical_alias,
                    "alteration_type": row.alteration_type,
                    "standard_variant": row.standard_variant,
                    "synonyms_for_search": syns,
                    "confidence": float(row.confidence) if row.confidence is not None else None,
                    "requires_clinician_review": row.requires_clinician_review,
                    "review_reason": row.review_reason
                })

        # 4. Fetch Prior Treatments
        prior_query = text("""
            SELECT pt.treatment_id, pt.profile_id, pt.drug_name, pt.generic_name
            FROM prior_treatments pt
            JOIN clinical_profiles cp ON pt.profile_id = cp.profile_id
            WHERE cp.patient_id = :patient_id
        """)
        priors_result = await db.execute(prior_query, {"patient_id": str(patient_id)})
        priors = []
        for r in priors_result.fetchall():
            priors.append({
                "treatment_id": str(r.treatment_id),
                "profile_id": str(r.profile_id),
                "drug_name": r.drug_name,
                "generic_name": r.generic_name
            })

        # 5. Fetch Current Treatments
        current_query = text("""
            SELECT current_treatment_id, patient_id, regimen_name, treatment_line, start_date, created_at
            FROM current_treatments
            WHERE patient_id = :patient_id
        """)
        currents_result = await db.execute(current_query, {"patient_id": str(patient_id)})
        currents = currents_result.fetchall()

        structured_currents = []
        current_drugs = []
        for ct in currents:
            drug_query = text("""
                SELECT drug_id, current_treatment_id, input_name, generic_name, brand_name, route, cycle
                FROM treatment_drugs
                WHERE current_treatment_id = :current_treatment_id
            """)
            drugs_result = await db.execute(drug_query, {"current_treatment_id": str(ct.current_treatment_id)})
            drugs = []
            for r in drugs_result.fetchall():
                drug_item = {
                    "drug_id": str(r.drug_id),
                    "current_treatment_id": str(r.current_treatment_id),
                    "input_name": r.input_name,
                    "generic_name": r.generic_name,
                    "brand_name": r.brand_name,
                    "route": r.route,
                    "cycle": r.cycle
                }
                drugs.append(drug_item)
                current_drugs.append(drug_item)

            structured_currents.append({
                "current_treatment_id": str(ct.current_treatment_id),
                "patient_id": str(ct.patient_id),
                "regimen_name": ct.regimen_name,
                "treatment_line": ct.treatment_line,
                "start_date": str(ct.start_date) if ct.start_date else None,
                "created_at": ct.created_at,
                "drugs": drugs
            })

        # 6. Literature Search (Biomarker-Drug combination)
        literature_results = []
        genes = list(set([bm["standard_gene_symbol"] for bm in biomarkers if bm.get("standard_gene_symbol")]))
        drugs_for_query = list(set([d["generic_name"] or d["input_name"] for d in current_drugs]))

        for gene in genes:
            for drug in drugs_for_query:
                max_results = 3
                cache_key = self._make_cache_key(gene, drug, max_results)
                cached = await self._get_pubmed_cache(db, cache_key)

                articles = []
                if cached is not None:
                    articles = cached
                else:
                    try:
                        search_result = await pubmed_client.search(gene, drug, max_results)
                        pmids = search_result["pmids"]
                        articles_raw = await pubmed_client.fetch_abstracts(pmids)

                        if not request.skip_detailed and articles_raw:
                            articles_raw = await summarizer.enrich(articles_raw, gene, drug)

                        await self._save_pubmed_cache(db, cache_key, articles_raw)
                        articles = articles_raw
                    except Exception as exc:
                        logger.error(f"PubMed search failed in report generator for gene={gene}, drug={drug}: {exc}")
                        articles = []

                literature_results.append({
                    "gene_symbol": gene,
                    "drug_name": drug,
                    "articles": articles
                })

        # 7. FDA Label Search (if requested)
        fda_labels = []
        if request.include_fda:
            for drug in drugs_for_query:
                try:
                    fda_res = await fda_label_processor.process_label(
                        drug_name=drug,
                        skip_summary=request.skip_detailed
                    )
                    if fda_res:
                        fda_labels.append(fda_res)
                except Exception as exc:
                    logger.error(f"FDA label fetching failed for drug={drug}: {exc}")

        # Construct final dict data
        report_data = {
            "patient_id": uuid.UUID(str(patient_row.patient_id)),
            "patient_name": patient_name,
            "patient_age": patient_row.age,
            "patient_sex": patient_row.sex,
            "cancer_type": profile_row.cancer_type if profile_row else None,
            "stage": profile_row.stage if profile_row else None,
            "treatment_intent": profile_row.treatment_intent if profile_row else None,
            "biomarkers": biomarkers,
            "prior_treatments": priors,
            "current_treatments": structured_currents,
            "literature_results": literature_results,
            "fda_labels": fda_labels,
            "generated_at": datetime.now(timezone.utc)
        }

        # 8. Render HTML report
        html_report = self._render_html(report_data)
        report_data["html_report"] = html_report

        duration = int((datetime.now() - start_time).total_seconds() * 1000)
        log_operation(
            module="report",
            input_summary=f"patient_id={patient_id}, include_fda={request.include_fda}",
            output_summary=f"literature_combinations={len(literature_results)}, fda_labels={len(fda_labels)}",
            duration_ms=duration,
            message="Report generation completed successfully."
        )

        return report_data

    def _render_html(self, data: Dict[str, Any]) -> str:
        """Renders the HTML report template with patient data."""
        generated_str = data["generated_at"].strftime("%Y-%m-%d %H:%M:%S")
        sex_kr = "남성" if data["patient_sex"] == "male" else ("여성" if data["patient_sex"] == "female" else "기타")
        age_str = f"{data['patient_age']}세"

        # Biomarkers HTML
        biomarkers_html = ""
        if data["biomarkers"]:
            biomarkers_html += "<ul>"
            for bm in data["biomarkers"]:
                gene = bm.get("standard_gene_symbol") or bm.get("raw_input")
                variant = f" ({bm.get('standard_variant')})" if bm.get("standard_variant") else ""
                alias = f" / {bm.get('clinical_alias')}" if bm.get("clinical_alias") else ""
                alteration = f" [{bm.get('alteration_type')}]" if bm.get("alteration_type") else ""
                review_badge = " <span class='badge warning'>검토 필요</span>" if bm.get("requires_clinician_review") else ""
                biomarkers_html += f"<li><strong>{gene}</strong>{variant}{alias}{alteration}{review_badge}</li>"
            biomarkers_html += "</ul>"
        else:
            biomarkers_html = "<p class='no-data'>등록된 바이오마커 정보가 없습니다.</p>"

        # Prior treatments HTML
        priors_html = ""
        if data["prior_treatments"]:
            priors_html += "<ul>"
            for pt in data["prior_treatments"]:
                generic = f" ({pt['generic_name']})" if pt.get("generic_name") else ""
                priors_html += f"<li>{pt['drug_name']}{generic}</li>"
            priors_html += "</ul>"
        else:
            priors_html = "<p class='no-data'>이전 치료 이력이 없습니다.</p>"

        # Current treatments HTML
        currents_html = ""
        if data["current_treatments"]:
            for ct in data["current_treatments"]:
                regimen = ct.get("regimen_name") or "미지정 요법"
                line = f" ({ct.get('treatment_line')})" if ct.get("treatment_line") else ""
                start = f"시작일: {ct.get('start_date')}" if ct.get("start_date") else ""
                drugs_list = []
                for d in ct.get("drugs", []):
                    d_name = d.get("generic_name") or d.get("input_name")
                    brand = f" [{d.get('brand_name')}]" if d.get("brand_name") else ""
                    route = f" ({d.get('route')})" if d.get("route") else ""
                    cycle = f" - {d.get('cycle')}" if d.get("cycle") else ""
                    drugs_list.append(f"<li>{d_name}{brand}{route}{cycle}</li>")
                drugs_str = f"<ul>{''.join(drugs_list)}</ul>" if drugs_list else "<p>처방 약물 없음</p>"
                currents_html += f"""
                <div class='treatment-item'>
                    <h4>{regimen}{line}</h4>
                    <p class='text-muted'>{start}</p>
                    {drugs_str}
                </div>
                """
        else:
            currents_html = "<p class='no-data'>현재 설정된 치료 정보가 없습니다.</p>"

        # Select single landmark article across all literature combinations
        landmark_article = None
        all_articles = []
        if data["literature_results"]:
            for lr in data["literature_results"]:
                for art in lr.get("articles", []):
                    all_articles.append((lr["gene_symbol"], lr["drug_name"], art))
        
        if all_articles:
            # Sort articles to find the best landmark trial
            def get_rank_score(item):
                """Calculates a rank score for a literature article based on relevance and clinical phase.

                Args:
                    item: Tuple containing matching indices and article details.

                Returns:
                    Float representing the rank priority score.
                """
                _, _, art = item
                score = float(art.get("relevance_score") or 0.0)
                title_lower = (art.get("title") or "").lower()
                abstract_lower = (art.get("abstract") or "").lower()
                
                # Boost for Phase 3
                if "phase 3" in title_lower or "phase iii" in title_lower or "phase 3" in abstract_lower or "phase iii" in abstract_lower:
                    score += 2.0
                # Boost for Phase 2
                elif "phase 2" in title_lower or "phase ii" in title_lower or "phase 2" in abstract_lower or "phase ii" in abstract_lower:
                    score += 1.0
                
                # Boost for landmark oncology trial keywords
                landmark_keywords = ["flaura", "keynote", "checkmate", "adaura", "monarch", "pacific", "passion", "alep"]
                if any(kw in title_lower or kw in abstract_lower for kw in landmark_keywords):
                    score += 1.5
                return score
            
            all_articles.sort(key=get_rank_score, reverse=True)
            landmark_gene, landmark_drug, landmark_article = all_articles[0]

        # Literature results HTML
        lit_html = ""
        if landmark_article:
            title = landmark_article.get("title", "제목 없음")
            korean_sum = landmark_article.get("korean_summary") or "요약문이 제공되지 않았습니다."
            pubmed_url = landmark_article.get("pubmed_url") or "#"
            pub_date = f" ({landmark_article.get('pub_date')})" if landmark_article.get('pub_date') else ""
            
            # Determine phase for display
            title_lower = title.lower()
            abstract_lower = (landmark_article.get("abstract") or "").lower()
            phase_label = "임상 3상 연구 (Phase III)"
            if "phase 2" in title_lower or "phase ii" in title_lower or "phase 2" in abstract_lower or "phase ii" in abstract_lower:
                phase_label = "임상 2상 연구 (Phase II)"
            elif "phase 1" in title_lower or "phase i" in title_lower or "phase 1" in abstract_lower or "phase i" in abstract_lower:
                phase_label = "임상 1상 연구 (Phase I)"

            lit_html = f"""
            <div class='literature-combo'>
                <h3>FDA 승인 근거 핵심 임상연구 안내 ({landmark_gene} 변이 + {landmark_drug} 치료법)</h3>
                <div class='article-item' style='background-color: var(--primary-light); border-left: 4px solid var(--primary); padding: 1.5rem; border-radius: 8px;'>
                    <h4 style='margin-top: 0; color: var(--primary);'>{title}{pub_date}</h4>
                    <p style='margin: 0.5rem 0; font-size: 0.9rem;'><strong>연구 분류:</strong> <span class='badge info' style='margin-left: 0;'>{phase_label}</span></p>
                    <div style='margin-top: 1rem; border-top: 1px solid var(--border-color); padding-top: 1rem;'>
                        <strong>💡 임상시험 결과 요약 (치료 효과 및 부작용):</strong>
                        <blockquote class='korean-summary' style='font-style: normal; margin-top: 0.5rem; font-size: 1.05rem; line-height: 1.7;'>
                            {korean_sum}
                        </blockquote>
                    </div>
                    <p class='pubmed-link-container' style='margin-top: 1rem;'><a href='{pubmed_url}' target='_blank' class='pubmed-link'>PubMed 공식 논문 원본 보기 &rarr;</a></p>
                </div>
            </div>
            """
        else:
            lit_html = "<p class='no-data'>이 치료 조합에 해당하는 승인 근거 임상 연구(3상/2상) 문헌 정보가 없습니다.</p>"

        # FDA labels HTML
        fda_html = ""
        if data["fda_labels"]:
            for fl in data["fda_labels"]:
                d_name = fl.get("drug_name")
                brand = f" ({fl.get('brand_name')})" if fl.get("brand_name") else ""
                warnings = fl.get("warnings") or "정보 없음"
                adverse = fl.get("adverse_reactions") or "정보 없음"
                biomarkers_g = fl.get("biomarker_guidelines") or "특이사항 없음"
                url = fl.get("fda_url")
                url_html = f"<p class='fda-link-container'><a href='{url}' target='_blank' class='fda-link'>DailyMed 공식 라벨 보기 &rarr;</a></p>" if url else ""

                fda_html += f"""
                <div class='fda-item'>
                    <h3>약물 라벨: {d_name}{brand}</h3>
                    <div class='fda-grid'>
                        <div class='fda-section'>
                            <h5>경고 및 주의사항 (Warnings)</h5>
                            <p>{warnings}</p>
                        </div>
                        <div class='fda-section'>
                            <h5>부작용 (Adverse Reactions)</h5>
                            <p>{adverse}</p>
                        </div>
                    </div>
                    <div class='fda-biomarker-box'>
                        <h5>바이오마커 관련 지시사항</h5>
                        <p>{biomarkers_g}</p>
                    </div>
                    {url_html}
                </div>
                """
        else:
            fda_html = "<p class='no-data'>FDA 라벨 요약 정보가 없습니다.</p>"

        # Unified responsive Premium HTML layout
        html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <title>환자 임상 보고서 - {data['patient_name']}</title>
    <style>
        :root {{
            --bg-color: #f8fafc;
            --card-bg: #ffffff;
            --text-main: #0f172a;
            --text-muted: #64748b;
            --primary: #2563eb;
            --primary-light: #eff6ff;
            --success: #10b981;
            --success-light: #ecfdf5;
            --warning: #f59e0b;
            --warning-light: #fef3c7;
            --border-color: #e2e8f0;
            --shadow: 0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.1);
            --font-family: 'Inter', 'Noto Sans KR', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        }}

        @media (prefers-color-scheme: dark) {{
            :root {{
                --bg-color: #0f172a;
                --card-bg: #1e293b;
                --text-main: #f8fafc;
                --text-muted: #94a3b8;
                --primary: #3b82f6;
                --primary-light: #1e3a8a;
                --success: #10b981;
                --success-light: #064e3b;
                --warning: #fbbf24;
                --warning-light: #78350f;
                --border-color: #334155;
                --shadow: 0 4px 6px -1px rgb(0 0 0 / 0.3), 0 2px 4px -2px rgb(0 0 0 / 0.3);
            }}
        }}

        body {{
            background-color: var(--bg-color);
            color: var(--text-main);
            font-family: var(--font-family);
            line-height: 1.6;
            margin: 0;
            padding: 2rem 1rem;
        }}

        .report-container {{
            max-width: 1000px;
            margin: 0 auto;
        }}

        header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 2px solid var(--primary);
            padding-bottom: 1rem;
            margin-bottom: 2rem;
        }}

        header h1 {{
            margin: 0;
            color: var(--primary);
            font-size: 2.2rem;
            font-weight: 800;
        }}

        .meta-info {{
            text-align: right;
            font-size: 0.9rem;
            color: var(--text-muted);
        }}

        .grid-2 {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 1.5rem;
            margin-bottom: 1.5rem;
        }}

        .card {{
            background-color: var(--card-bg);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            box-shadow: var(--shadow);
            padding: 1.5rem;
            margin-bottom: 1.5rem;
        }}

        .card h2 {{
            margin-top: 0;
            margin-bottom: 1rem;
            color: var(--primary);
            font-size: 1.3rem;
            border-bottom: 1px solid var(--border-color);
            padding-bottom: 0.5rem;
        }}

        .patient-table {{
            width: 100%;
            border-collapse: collapse;
        }}

        .patient-table th, .patient-table td {{
            padding: 0.6rem 0.8rem;
            text-align: left;
        }}

        .patient-table th {{
            color: var(--text-muted);
            font-weight: 600;
            width: 35%;
        }}

        .patient-table td {{
            font-weight: 700;
        }}

        ul {{
            margin: 0;
            padding-left: 1.2rem;
        }}

        li {{
            margin-bottom: 0.5rem;
        }}

        .badge {{
            display: inline-block;
            padding: 0.2rem 0.5rem;
            font-size: 0.75rem;
            font-weight: 700;
            border-radius: 6px;
            margin-left: 0.5rem;
        }}

        .badge.warning {{
            background-color: var(--warning-light);
            color: var(--warning);
        }}

        .badge.info {{
            background-color: var(--primary-light);
            color: var(--primary);
        }}

        .treatment-item {{
            border-left: 3px solid var(--primary);
            padding-left: 1rem;
            margin-bottom: 1rem;
        }}

        .treatment-item h4 {{
            margin: 0 0 0.2rem 0;
            font-size: 1.1rem;
        }}

        .literature-combo {{
            margin-bottom: 2rem;
            border-bottom: 1px dashed var(--border-color);
            padding-bottom: 1.5rem;
        }}

        .literature-combo:last-child {{
            border-bottom: none;
            padding-bottom: 0;
        }}

        .literature-combo h3 {{
            color: var(--primary);
            font-size: 1.2rem;
            margin-top: 0;
            margin-bottom: 1rem;
        }}

        .article-item {{
            margin-bottom: 1.2rem;
            background-color: var(--primary-light);
            border-radius: 8px;
            padding: 1rem;
        }}

        .article-item h5 {{
            margin: 0 0 0.5rem 0;
            font-size: 1.05rem;
            color: var(--text-main);
        }}

        .korean-summary {{
            margin: 0.5rem 0;
            font-style: italic;
            color: var(--text-main);
            border-left: 2px solid var(--primary);
            padding-left: 0.8rem;
        }}

        .pubmed-link-container {{
            margin: 0.5rem 0 0 0;
            text-align: right;
        }}

        .pubmed-link, .fda-link {{
            color: var(--primary);
            text-decoration: none;
            font-size: 0.85rem;
            font-weight: 700;
        }}

        .pubmed-link:hover, .fda-link:hover {{
            text-decoration: underline;
        }}

        .fda-item {{
            margin-bottom: 2rem;
        }}

        .fda-item h3 {{
            color: var(--success);
            font-size: 1.3rem;
            margin-top: 0;
            margin-bottom: 1rem;
            border-bottom: 1px solid var(--border-color);
            padding-bottom: 0.5rem;
        }}

        .fda-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 1rem;
            margin-bottom: 1rem;
        }}

        .fda-section {{
            background-color: var(--bg-color);
            border-radius: 8px;
            padding: 0.8rem;
            border: 1px solid var(--border-color);
        }}

        .fda-section h5 {{
            margin: 0 0 0.4rem 0;
            color: var(--success);
            font-size: 0.95rem;
        }}

        .fda-section p {{
            margin: 0;
            font-size: 0.9rem;
        }}

        .fda-biomarker-box {{
            background-color: var(--success-light);
            border-left: 4px solid var(--success);
            border-radius: 4px;
            padding: 1rem;
            margin-bottom: 1rem;
        }}

        .fda-biomarker-box h5 {{
            margin: 0 0 0.4rem 0;
            color: var(--success);
            font-size: 1rem;
        }}

        .fda-biomarker-box p {{
            margin: 0;
            font-size: 0.95rem;
            font-weight: 700;
        }}

        .fda-link-container {{
            text-align: right;
            margin: 0;
        }}

        .no-data {{
            color: var(--text-muted);
            font-style: italic;
            margin: 0;
        }}
    </style>
</head>
<body>
    <div class="report-container">
        <header>
            <h1>환자 임상 보고서</h1>
            <div class="meta-info">
                생성 일시: {generated_str}<br>
                주치의 서명 필요
            </div>
        </header>

        <div class="grid-2">
            <div class="card">
                <h2>환자 기본 정보</h2>
                <table class="patient-table">
                    <tr><th>이름</th><td>{data['patient_name']}</td></tr>
                    <tr><th>환자 ID</th><td>{data['patient_id']}</td></tr>
                    <tr><th>성별 / 나이</th><td>{sex_kr} / {age_str}</td></tr>
                    <tr><th>진단 암종</th><td>{data['cancer_type'] or "미지정"}</td></tr>
                    <tr><th>병기 (Stage)</th><td>{data['stage'] or "미지정"}</td></tr>
                    <tr><th>치료 목표</th><td>{data['treatment_intent'] or "미지정"}</td></tr>
                </table>
            </div>

            <div class="card">
                <h2>바이오마커 분석</h2>
                {biomarkers_html}
            </div>
        </div>

        <div class="card">
            <h2>치료 이력</h2>
            <div class="grid-2">
                <div>
                    <h3>이전 치료 이력 (Prior Treatments)</h3>
                    {priors_html}
                </div>
                <div>
                    <h3>현재 치료 및 약물 (Current Regimens)</h3>
                    {currents_html}
                </div>
            </div>
        </div>

        <div class="card">
            <h2>최신 문헌 분석 및 요약</h2>
            {lit_html}
        </div>

        <div class="card">
            <h2>부작용 및 주의사항</h2>
            {fda_html}
        </div>
    </div>
</body>
</html>"""
        return html


# Module-level singleton
report_generator = ReportGenerator()
