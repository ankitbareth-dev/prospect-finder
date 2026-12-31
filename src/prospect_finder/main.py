import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.exc import TimeoutError as DatabaseTimeout

from prospect_finder.api.routes import api_router
from prospect_finder.core.database import engine
from prospect_finder.modules.auth.controller import clear_session_cookie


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
)

app.include_router(api_router, prefix="/api/v1")


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    route = getattr(request.scope.get("route"), "name", None)
    logging.getLogger(__name__).error(
        "Database failure on %s: %s", route, type(exc).__name__
    )
    unavailable = isinstance(exc, (OperationalError, DatabaseTimeout))
    detail = (
        "Service temporarily unavailable" if unavailable else "Internal server error"
    )
    if route == "auth_logout":
        detail = "Cookie cleared, but server-side logout could not be confirmed"
    response = JSONResponse({"detail": detail}, status_code=503 if unavailable else 500)
    if route == "auth_logout":
        clear_session_cookie(response)
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    if getattr(request.scope.get("route"), "name", None) != "login_route":
        return await request_validation_exception_handler(request, exc)
    return JSONResponse(
        {
            "detail": [
                {"loc": error["loc"], "type": error["type"], "msg": error["msg"]}
                for error in exc.errors()
            ]
        },
        status_code=422,
    )
