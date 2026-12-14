from fastapi import FastAPI, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.config import get_settings
from src.database import get_db
from src.routes.auth import router as auth_router
from src.routes.tasks import router as tasks_router

settings = get_settings()
app = FastAPI(title=settings.app_name, version="2.0.0")
app.include_router(auth_router, prefix=settings.api_v1_prefix)
app.include_router(tasks_router, prefix=settings.api_v1_prefix)


@app.get("/health", tags=["health"])
@app.get("/health/live", tags=["health"])
def liveness_check() -> dict[str, str]:
    """Report that the API process is running without depending on external services."""
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"])
def readiness_check(db: Session = __import__("fastapi").Depends(get_db)) -> dict[str, str]:
    """Report readiness only when the configured database can execute a query."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from None
    return {"status": "ok", "database": "ok"}
