import logging
from collections.abc import Mapping

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.exc import TimeoutError as DatabaseTimeout
from starlette.exceptions import HTTPException

from prospect_finder.api.responses import ErrorDetail, Failure, InvalidField
from prospect_finder.modules.auth.controller import clear_session_cookie

logger = logging.getLogger(__name__)


class PublicAPIError(HTTPException):
    """Only use fixed, client-safe messages and codes."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(status, message)
        self.code = code


def failure(
    status: int,
    code: str,
    message: str,
    *,
    headers: Mapping[str, str] | None = None,
    fields: list[InvalidField] | None = None,
) -> JSONResponse:
    body = Failure(message=message, error=ErrorDetail(code=code, fields=fields))
    return JSONResponse(
        body.model_dump(mode="json"), status_code=status, headers=headers
    )


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        if isinstance(exc, PublicAPIError):
            return failure(exc.status_code, exc.code, exc.detail)
        codes = {
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            405: "METHOD_NOT_ALLOWED",
            429: "RATE_LIMITED",
        }
        code = codes.get(exc.status_code, "HTTP_ERROR")
        if (
            exc.status_code == 401
            and getattr(request.scope.get("route"), "name", None) == "login_route"
        ):
            code = "INVALID_CREDENTIALS"
        message = exc.detail if exc.status_code < 500 else "Request failed"
        return failure(exc.status_code, code, message, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        fields = [
            InvalidField(location=list(e["loc"]), type=e["type"]) for e in exc.errors()
        ]
        return failure(422, "VALIDATION_ERROR", "Invalid request", fields=fields)

    @app.exception_handler(SQLAlchemyError)
    @app.exception_handler(Exception)
    async def server_error(request: Request, exc: Exception) -> JSONResponse:
        route = getattr(request.scope.get("route"), "name", None)
        logger.error("Request failed on %s: %s", route, type(exc).__name__)
        status, code, message = 500, "INTERNAL_ERROR", "Internal server error"
        if isinstance(exc, (OperationalError, DatabaseTimeout)):
            status, code, message = (
                503,
                "SERVICE_UNAVAILABLE",
                "Service temporarily unavailable",
            )
        if route == "auth_logout":
            response = failure(
                status,
                "LOGOUT_UNCONFIRMED",
                "Cookie cleared, but server-side logout could not be confirmed",
            )
            clear_session_cookie(response)
            return response
        return failure(status, code, message)
