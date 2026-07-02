"""Application Configuration.

Loads environment variables, database strings, API credentials, and global system flags.
"""

from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings class loaded from environment variables."""

    # Application details
    PROJECT_NAME: str = "patient-information-agent"
    ENV: str = "development"

    # Database URLs
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgrespassword@localhost:5432/patient_info_agent"
    SYNC_DATABASE_URL: Optional[str] = None

    # External APIs
    CLAUDE_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    NCBI_API_KEY: Optional[str] = None
    OPENFDA_API_KEY: Optional[str] = None
    RXNORM_API_KEY: Optional[str] = None

    # SMTP Settings
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None

    # Sensitive Data Encryption
    # Generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    ENCRYPTION_KEY: Optional[str] = None

    # AWS S3 Storage (optional, falls back to local filesystem if not set)
    AWS_ACCESS_KEY_ID: Optional[str] = None
    AWS_SECRET_ACCESS_KEY: Optional[str] = None
    AWS_S3_BUCKET: Optional[str] = None
    AWS_S3_REGION: str = "us-east-1"

    # SendGrid (optional, falls back to SMTP then debug stdout)
    SENDGRID_API_KEY: Optional[str] = None

    # Local PDF storage directory (used when S3 is not configured)
    PDF_STORAGE_PATH: str = "./storage/pdfs"

    # Load from .env or ../.env
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
