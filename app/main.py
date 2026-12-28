# fastapi
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# app
from app.api.v1.endpoints import auth, ai, tasks, schedules, memos, convert
from app.core.errors import register_exception_handlers
from app.core.config import get_settings


settings = get_settings()


app = FastAPI(title="Aiuto V2 API", version="1.0.0")
register_exception_handlers(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(
    auth.router,
    prefix="/api/v1/auth", 
    tags=["Authentication"])

app.include_router(
    ai.router,
    prefix="/api/v1/ai",
    tags=["AI Jobs"],
)

app.include_router(
    tasks.router,
    prefix="/api/v1/tasks",
    tags=["Tasks"],
)

app.include_router(
    schedules.router,
    prefix="/api/v1/schedules",
    tags=["Schedules"],
)

app.include_router(
    memos.router,
    prefix="/api/v1/memos",
    tags=["Memos"],
)

app.include_router(
    convert.router,
    prefix="/api/v1",
    tags=["Convert"],
)

@app.get("/health")
def health_check():
    return {"status": "ok"}