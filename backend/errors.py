import logging
from typing import Optional
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("backend")


class ApiError(Exception):
    def __init__(self, status: int, error: str, message: str, fields: Optional[dict[str, str]] = None) -> None:
        super().__init__(message)
        self.status = status
        self.error = error
        self.message = message
        self.fields = fields


def body_of(error: str, message: str, fields: Optional[dict[str, str]] = None) -> dict:
    body = {"error": error, "message": message}
    if fields:
        body["fields"] = fields
    return body


async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse(status_code=exc.status, content=body_of(exc.error, exc.message, exc.fields))


async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    fields: dict[str, str] = {}
    for err in exc.errors():
        parts = [str(p) for p in err["loc"] if p not in ("body", "query", "path")]
        key = ".".join(parts)
        if not key or key.isdigit():
            key = "body"
        fields.setdefault(key, str(err["msg"]).removeprefix("Value error, "))
    return JSONResponse(status_code=400, content=body_of("validation_error", "request body is invalid", fields))


async def http_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    names = {400: "bad_request", 401: "not_authenticated", 403: "forbidden", 404: "not_found", 405: "method_not_allowed"}
    error = names.get(exc.status_code, "http_error")
    message = str(exc.detail) if exc.detail else error.replace("_", " ")
    return JSONResponse(status_code=exc.status_code, content=body_of(error, message))


async def unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
    log.error("unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse(status_code=500, content=body_of("internal_error", "unexpected server error"))


def install_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(RequestValidationError, validation_handler)
    app.add_exception_handler(StarletteHTTPException, http_handler)
    app.add_exception_handler(Exception, unhandled_handler)
