from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
from pydantic import Field



class Settings(BaseSettings):
    # 보안필드
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # DB 필드
    postgres_user: str
    postgres_password: str
    postgres_host: str
    postgres_port: int = 5432
    postgres_db: str
    # DB 접속 대기 시간(초): DB가 응답하지 않을 때 이 시간 안에 실패. libpq는 2초 미만을 권하지 않음
    db_connect_timeout: int = Field(default=5, ge=2)

    # redis 필드
    redis_host: str
    redis_port: int = 6379
    redis_db: int = 0

    gemini_api_key: str
    nvidia_api_key: str | None = None

    llm_chain: str = (
        "gemini:gemini-3.5-flash-lite"
    )

    cors_origins: list[str] = ["http://localhost:5173"]

    # 공개 서버 보호: 기본은 가입 닫음
    allow_signup: bool = False
    # LLM 호출 상한: 계정당 최근 1시간 입력 수 (Gemini 3.5 Flash Lite 무료 RPM 15·RPD 500 기준)
    llm_hourly_limit: int = Field(
        default=15, ge=1
    )
    # 전체 계정 합계 상한: 최근 24시간 400
    llm_total_daily_limit: int = Field(
        default=400, ge=1
    )
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # FastAPI 앱 본체에서 사용할 비동기 접속 URL(asyncpg)
    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://"
            f"{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    # Alembic 마이그레이션에서 사용할 동기 접속 URL(psycopg)
    @property
    def database_sync_url(self) -> str:
        return (
            f"postgresql+psycopg://"
            f"{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        return(
            f"redis://"
            f"{self.redis_host}:{self.redis_port}/{self.redis_db}"
        )

@lru_cache
def get_settings() -> Settings:
    return Settings()
