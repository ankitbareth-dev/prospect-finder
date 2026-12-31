from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from prospect_finder.api.errors import register_error_handlers
from prospect_finder.api.routes import api_router
from prospect_finder.core.config import settings
from prospect_finder.core.database import engine
from prospect_finder.modules.auth.dependencies import require_session


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        print("Database connected successfully!")

    except Exception:
        print("Database connection failed!")
        raise

    yield

    engine.dispose()


app = FastAPI(
    title="Prospect Finder API",
    description="Backend API for Prospect Finder.",
    version="0.1.0",
    lifespan=lifespan,
    dependencies=[Depends(require_session)],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Content-Type"],
    expose_headers=["Retry-After"],
)
app.include_router(api_router, prefix="/api/v1")
register_error_handlers(app)
