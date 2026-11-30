# fastapi
from fastapi import FastAPI

# app
from app.api.v1.endpoints import auth, ai, tasks, schedules, memos
from app.core.errors import register_exception_handlers



app = FastAPI(title="Aiuto V2 API", version="1.0.0")
register_exception_handlers(app)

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

@app.get("/health")
def health_check():
    return {"status": "ok"}