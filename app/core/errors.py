from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException



ERROR_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED", # 허용하지 않은 메서드
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    429: "TOO_MANY_REQUESTS",
}

async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = ERROR_CODES.get(exc.status_code, "HTTP_ERROR")
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": code, "message": exc.detail},
        headers=exc.headers,
    )

async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    details = []
    for err in exc.errors():
        parts = err["loc"][1:] or err["loc"]
        field = ".".join(str(p) for p in parts)
        details.append({"field": field, "message": err["msg"]})

    return JSONResponse(
        status_code=422,
        content={"code": "VALIDATION_ERROR", "message": "입력값이 올바르지 않습니다.", "details": details},
    )

async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={"code": "INTERNAL_ERROR", "message": "서버 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."},
    )

def register_exception_handlers(app: FastAPI) -> None:
    # main.py가 만든 app을 받아 처리기 표에 세 줄을 적음
    app.add_exception_handler(StarletteHTTPException, http_error)
    app.add_exception_handler(RequestValidationError, validation_error)
    app.add_exception_handler(Exception, unexpected_error)
    