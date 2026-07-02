"""Report Generation and Delivery API Router.

Exposes endpoints to generate clinical patient reports and email them as PDF files.
"""

import re
import uuid
from fastapi import APIRouter, Depends, Query, status, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from app.db.session import get_db
from app.core.security import verify_clinician_role
from app.core.logging import logger
from app.core.mail import send_report_email
from app.core.storage import save_pdf
from app.modules.report.service import report_generator
from app.schemas.report import ReportRequest, ReportResponse

router = APIRouter(prefix="/api/report", tags=["report"])

# CSS var() fallback map for xhtml2pdf compatibility.
# xhtml2pdf (ReportLab backend) does not support CSS custom properties.
_CSS_VAR_FALLBACKS: dict[str, str] = {
    "--border-color": "#dee2e6",
    "--bg-color": "#ffffff",
    "--text-color": "#212529",
    "--primary-color": "#0d6efd",
    "--secondary-color": "#6c757d",
    "--warning-color": "#ffc107",
    "--danger-color": "#dc3545",
    "--success-color": "#198754",
    "--info-color": "#0dcaf0",
    "--muted-color": "#6c757d",
}


def _sanitize_html_for_pdf(html: str) -> str:
    """Replaces CSS custom property references (var(--*)) with static fallback values.

    xhtml2pdf does not support CSS custom properties (e.g. ``var(--border-color)``).
    This function substitutes known variables with their fallback hex values and
    strips any remaining unrecognised ``var(...)`` calls to prevent parse errors.

    Args:
        html: Raw HTML string potentially containing CSS custom properties.

    Returns:
        HTML string with all ``var(...)`` expressions replaced or removed.
    """
    def _replace_var(match: re.Match) -> str:  # type: ignore[type-arg]
        var_name = match.group(1).strip()
        return _CSS_VAR_FALLBACKS.get(var_name, match.group(2) or "inherit")

    # Replace var(--name, fallback) and var(--name)
    pattern = re.compile(r"var\(\s*([\w-]+)\s*(?:,\s*([^)]+))?\)")
    return pattern.sub(_replace_var, html)



@router.post(
    "",
    response_model=ReportResponse,
    dependencies=[Depends(verify_clinician_role)],
    summary="Generate a comprehensive clinical report for a patient"
)
async def generate_report(
    payload: ReportRequest,
    db: AsyncSession = Depends(get_db)
) -> ReportResponse:
    """Generates literature, FDA guidelines, and structured information for a patient."""
    result = await report_generator.generate(db, payload)
    return ReportResponse(**result)


@router.get(
    "/{patient_id}/html",
    response_class=HTMLResponse,
    dependencies=[Depends(verify_clinician_role)],
    summary="Get pre-rendered HTML report for a patient"
)
async def get_html_report(
    patient_id: uuid.UUID,
    include_fda: bool = Query(default=False),
    skip_detailed: bool = Query(default=False),
    db: AsyncSession = Depends(get_db)
) -> HTMLResponse:
    """Generates the patient report and returns it directly as an HTML response."""
    payload = ReportRequest(
        patient_id=patient_id,
        include_fda=include_fda,
        skip_detailed=skip_detailed
    )
    result = await report_generator.generate(db, payload)
    return HTMLResponse(content=result["html_report"], status_code=status.HTTP_200_OK)


@router.post(
    "/{patient_id}/send",
    dependencies=[Depends(verify_clinician_role)],
    summary="Generate PDF and send the approved report to the patient's email"
)
async def send_patient_report(
    patient_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
) -> JSONResponse:
    """Generates the HTML report, converts to PDF, uploads to storage, and sends via email.

    Steps:
        1. Fetch the patient's email from the DB (decrypted).
        2. Generate the full clinical report (HTML).
        3. Convert HTML → PDF using xhtml2pdf.
        4. Upload PDF to storage (S3 or local).
        5. Email the PDF to the patient.

    Args:
        patient_id: UUID of the patient.
        db: Async database session.

    Returns:
        JSON with ``status``, ``storage_uri``, and ``recipient`` fields.
    """
    from io import BytesIO
    from app.core.encryption import decrypt_data

    # 1. Fetch patient email
    patient_query = text(
        "SELECT name, email FROM patients WHERE patient_id = :pid"
    )
    result = await db.execute(patient_query, {"pid": str(patient_id)})
    row = result.fetchone()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    patient_name = row.name
    patient_email = row.email
    try:
        patient_name = decrypt_data(patient_name)
        patient_email = decrypt_data(patient_email)
    except Exception:
        pass  # Legacy plaintext row

    # 2. Generate report HTML
    payload = ReportRequest(
        patient_id=patient_id,
        include_fda=True,
        skip_detailed=False
    )
    report_data = await report_generator.generate(db, payload)
    html_content = report_data["html_report"]

    # 3. Convert HTML → PDF using xhtml2pdf
    try:
        from xhtml2pdf import pisa  # type: ignore

        # Sanitise CSS custom properties before passing to xhtml2pdf
        sanitized_html = _sanitize_html_for_pdf(html_content)
        pdf_buffer = BytesIO()
        pisa_status = pisa.CreatePDF(sanitized_html.encode("utf-8"), dest=pdf_buffer)
        if pisa_status.err:
            logger.error(f"xhtml2pdf conversion error for patient_id={patient_id}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="PDF conversion failed."
            )
        pdf_data = pdf_buffer.getvalue()
    except (ImportError, ValueError) as exc:
        logger.warning(f"PDF generation skipped ({type(exc).__name__}: {exc}); using HTML fallback.")
        pdf_data = html_content.encode("utf-8")

    # 4. Save PDF to storage
    filename = f"report_{patient_id}.pdf"
    storage_uri = save_pdf(filename, pdf_data)

    # 5. Send email
    await send_report_email(
        to_email=patient_email,
        patient_name=patient_name,
        pdf_data=pdf_data,
        filename=filename,
    )

    logger.info(
        f"Report sent: patient_id={patient_id} storage_uri={storage_uri} recipient={patient_email}"
    )

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "status": "sent",
            "storage_uri": storage_uri,
            "recipient": patient_email,
        },
    )
