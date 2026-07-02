"""PDF and file storage abstraction layer.

Provides a unified ``save_pdf`` interface that:
  - Uploads files to AWS S3 if ``AWS_S3_BUCKET`` + credentials are configured.
  - Falls back to local filesystem storage at ``settings.PDF_STORAGE_PATH``.

All paths are returned as a string suitable for audit logging and DB records.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from app.core.config import settings
from app.core.logging import logger


def _save_local(filename: str, pdf_data: bytes) -> str:
    """Saves PDF data to the local filesystem.

    Args:
        filename: Target filename (e.g. ``report_<uuid>.pdf``).
        pdf_data: Raw PDF bytes.

    Returns:
        Absolute path of the saved file.
    """
    storage_dir = Path(settings.PDF_STORAGE_PATH)
    storage_dir.mkdir(parents=True, exist_ok=True)
    target = storage_dir / filename
    target.write_bytes(pdf_data)
    logger.info(f"PDF saved locally: {target.resolve()}")
    return str(target.resolve())


def _save_s3(filename: str, pdf_data: bytes) -> str:
    """Uploads PDF data to AWS S3.

    Args:
        filename: S3 object key name.
        pdf_data: Raw PDF bytes.

    Returns:
        The S3 URI of the uploaded object (``s3://<bucket>/<filename>``).

    Raises:
        RuntimeError: If the upload fails.
    """
    try:
        import boto3  # type: ignore
        from botocore.exceptions import BotoCoreError, ClientError  # type: ignore

        client = boto3.client(
            "s3",
            region_name=settings.AWS_S3_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        )
        bucket = settings.AWS_S3_BUCKET
        client.put_object(
            Bucket=bucket,
            Key=filename,
            Body=pdf_data,
            ContentType="application/pdf",
        )
        s3_uri = f"s3://{bucket}/{filename}"
        logger.info(f"PDF uploaded to S3: {s3_uri}")
        return s3_uri
    except (BotoCoreError, ClientError) as exc:
        raise RuntimeError(f"S3 upload failed: {exc}") from exc


def save_pdf(filename: str, pdf_data: bytes) -> str:
    """Saves PDF data to storage (S3 if configured, else local filesystem).

    Args:
        filename: Target filename or S3 key (e.g. ``report_<patient_id>.pdf``).
        pdf_data: Raw bytes of the generated PDF document.

    Returns:
        A string URI to the saved file (local absolute path or ``s3://`` URI).
    """
    if (
        settings.AWS_S3_BUCKET
        and settings.AWS_ACCESS_KEY_ID
        and settings.AWS_SECRET_ACCESS_KEY
    ):
        return _save_s3(filename, pdf_data)
    return _save_local(filename, pdf_data)
