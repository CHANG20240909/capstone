"""OncoReport FastAPI Main Entrypoint.

Orchestrates application routers, middleware, startup events, and base endpoints.
"""

import time
from typing import Any
from fastapi import FastAPI, Request
from sqlalchemy import text
from app.core.config import settings
from app.core.logging import log_operation, logger
from app.db.session import engine
from app.api.patients import router as patients_router
from app.api.drugs import router as drugs_router
from app.api.biomarkers import router as biomarkers_router
from app.api.literature import router as literature_router
from app.api.fda import router as fda_router
from app.api.report import router as report_router

app = FastAPI(title=settings.PROJECT_NAME)
app.include_router(patients_router)
app.include_router(drugs_router)
app.include_router(biomarkers_router)
app.include_router(literature_router)
app.include_router(fda_router)
app.include_router(report_router)



@app.middleware("http")
async def log_requests(request: Request, call_next) -> Any:
    """Middleware to log HTTP requests with elapsed duration.

    Args:
        request: The incoming FastAPI request.
        call_next: The next request handler.

    Returns:
        The response from the handler.
    """
    start_time = time.time()

    # Process the request
    response = await call_next(request)

    duration_ms = int((time.time() - start_time) * 1000)

    # Log request details in structured JSON format
    log_operation(
        module="http_server",
        input_summary=f"{request.method} {request.url.path}",
        output_summary=f"status_code={response.status_code}",
        duration_ms=duration_ms,
        message="HTTP Request processed"
    )

    return response


@app.get("/api/health")
async def health_check() -> dict:
    """Endpoint for health checking the application and database connectivity.

    Returns:
        A dictionary containing health status details.
    """
    db_status = "disconnected"
    try:
        # Perform db connection check
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as e:
        logger.error(f"Database health check failed: {str(e)}")

    return {
        "status": "ok",
        "database": db_status,
        "project": settings.PROJECT_NAME
    }
