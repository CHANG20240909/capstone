"""Email delivery module for approved clinical reports.

Provides a single ``send_report_email`` function that dispatches the patient
PDF report according to the current environment:

  * **DEBUG mode** (``settings.ENV == "development"`` or any falsy production key):
    Logs the email payload to stdout and appends a structured entry to
    ``logs/email.log``.

  * **SendGrid API** (``SENDGRID_API_KEY`` is set):
    Sends via the SendGrid v3 Mail Send API using ``httpx``.

  * **SMTP** (``SMTP_HOST``, ``SMTP_USER``, ``SMTP_PASSWORD`` are all set):
    Sends via MIME-encoded email over TLS/STARTTLS using the stdlib
    ``smtplib`` (synchronous, run in executor to avoid blocking the loop).

Dispatching priority: SendGrid > SMTP > debug stdout.
"""

from __future__ import annotations

import asyncio
import json
import smtplib
import base64
from datetime import datetime, timezone
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

import httpx

from app.core.config import settings
from app.core.logging import logger

_EMAIL_LOG_PATH = Path(__file__).resolve().parents[3] / "logs" / "email.log"

_DISCLAIMER_KO = (
    "본 보고서는 의료진이 검토·승인한 항암치료 부작용 안내 자료입니다. "
    "치료 결정은 반드시 담당 의료진과 상의하십시오."
)


def _log_email_debug(
    recipient: str,
    patient_name: str,
    filename: str,
    pdf_size_bytes: int,
) -> None:
    """Emits a structured debug log to stdout and appends to email.log."""
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": "email_debug_send",
        "to": recipient,
        "patient_name": patient_name,
        "attachment": filename,
        "pdf_size_bytes": pdf_size_bytes,
        "subject": f"[{patient_name}]님의 항암치료 부작용 안내서",
    }
    print(f"[EMAIL DEBUG] {json.dumps(entry, ensure_ascii=False)}")
    try:
        _EMAIL_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(_EMAIL_LOG_PATH, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception as exc:
        logger.warning(f"Failed to write email.log: {exc}")


async def _send_via_sendgrid(
    recipient: str,
    patient_name: str,
    pdf_data: bytes,
    filename: str,
) -> None:
    """Dispatches email via SendGrid v3 Mail Send API.

    Args:
        recipient: Patient email address.
        patient_name: Patient name used in the subject and body.
        pdf_data: Raw PDF bytes to attach.
        filename: PDF attachment filename.

    Raises:
        RuntimeError: If the SendGrid API returns a non-2xx status.
    """
    subject = f"[{patient_name}]님의 항암치료 부작용 안내서"
    body_text = f"{_DISCLAIMER_KO}\n\n첨부 파일에서 상세 보고서를 확인하십시오."
    encoded_pdf = base64.b64encode(pdf_data).decode()

    payload = {
        "personalizations": [{"to": [{"email": recipient}]}],
        "from": {"email": settings.SMTP_USER or "no-reply@oncoreport.app"},
        "subject": subject,
        "content": [{"type": "text/plain", "value": body_text}],
        "attachments": [
            {
                "content": encoded_pdf,
                "type": "application/pdf",
                "filename": filename,
            }
        ],
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            "https://api.sendgrid.com/v3/mail/send",
            headers={
                "Authorization": f"Bearer {settings.SENDGRID_API_KEY}",
                "Content-Type": "application/json",
            },
            json=payload,
        )

    if resp.status_code not in (200, 202):
        raise RuntimeError(
            f"SendGrid API error {resp.status_code}: {resp.text[:500]}"
        )
    logger.info(f"Email sent via SendGrid to {recipient} (patient={patient_name})")


def _send_via_smtp_sync(
    recipient: str,
    patient_name: str,
    pdf_data: bytes,
    filename: str,
) -> None:
    """Sends email via SMTP (synchronous; intended to be run in an executor).

    Args:
        recipient: Patient email address.
        patient_name: Patient name used in the subject.
        pdf_data: Raw PDF bytes to attach.
        filename: PDF attachment filename.

    Raises:
        RuntimeError: If the SMTP connection or transmission fails.
    """
    subject = f"[{patient_name}]님의 항암치료 부작용 안내서"
    body_text = f"{_DISCLAIMER_KO}\n\n첨부 파일에서 상세 보고서를 확인하십시오."

    msg = MIMEMultipart()
    msg["From"] = settings.SMTP_USER or "no-reply@oncoreport.app"
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.attach(MIMEText(body_text, "plain", "utf-8"))

    attachment = MIMEApplication(pdf_data, _subtype="pdf")
    attachment.add_header("Content-Disposition", "attachment", filename=filename)
    msg.attach(attachment)

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=30) as server:
            server.ehlo()
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.sendmail(msg["From"], [recipient], msg.as_string())
        logger.info(f"Email sent via SMTP to {recipient} (patient={patient_name})")
    except smtplib.SMTPException as exc:
        raise RuntimeError(f"SMTP send failed: {exc}") from exc


async def send_report_email(
    to_email: str,
    patient_name: str,
    pdf_data: bytes,
    filename: str,
) -> None:
    """Sends the approved patient clinical report via email.

    Dispatch priority: SendGrid API > SMTP > debug stdout logging.

    Args:
        to_email: Recipient email address (patient or caregiver).
        patient_name: Patient name for subject / body personalisation.
        pdf_data: Raw bytes of the approved PDF report.
        filename: Attachment filename (e.g. ``report_<patient_id>.pdf``).
    """
    is_debug = settings.ENV == "development" or not (
        settings.SENDGRID_API_KEY or (settings.SMTP_USER and settings.SMTP_PASSWORD)
    )

    if is_debug:
        _log_email_debug(to_email, patient_name, filename, len(pdf_data))
        return

    if settings.SENDGRID_API_KEY:
        await _send_via_sendgrid(to_email, patient_name, pdf_data, filename)
        return

    # SMTP fallback (run sync function in executor to avoid blocking event loop)
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(
        None,
        _send_via_smtp_sync,
        to_email,
        patient_name,
        pdf_data,
        filename,
    )
