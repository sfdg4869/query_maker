import os
from functools import lru_cache
from pathlib import Path
from tempfile import gettempdir

from dotenv import load_dotenv
from pydantic import BaseModel, Field, SecretStr, model_validator

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PROFILES_SQLITE_PATH = PROJECT_ROOT / "data" / "connection_profiles.sqlite3"
DEFAULT_EXPORT_TEMP_DIR = Path(gettempdir()) / "query_maker_exports"


class Settings(BaseModel):
    app_name: str = Field(default="AI DB Client API")
    default_select_limit: int = Field(default=100, ge=1)
    max_select_limit: int = Field(default=1000, ge=1)
    postgres_connect_timeout_seconds: float = Field(default=5.0, gt=0)
    postgres_command_timeout_seconds: float = Field(default=10.0, gt=0)
    oracle_connect_timeout_seconds: float = Field(default=5.0, gt=0)
    oracle_call_timeout_seconds: float = Field(default=10.0, gt=0)
    pool_min_size: int = Field(default=1, ge=1)
    pool_max_size: int = Field(default=5, ge=1)
    profiles_sqlite_path: Path = Field(default=DEFAULT_PROFILES_SQLITE_PATH)
    export_max_rows: int = Field(default=100_000, ge=1)
    export_retention_seconds: int = Field(default=3600, ge=60)
    export_temp_dir: Path = Field(default=DEFAULT_EXPORT_TEMP_DIR)
    openai_api_key: SecretStr | None = None
    openai_model: str = Field(default="gpt-5-mini", min_length=1)
    openai_timeout_seconds: float = Field(default=30.0, gt=0)
    openai_base_url: str | None = None
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    @model_validator(mode="after")
    def validate_limits(self) -> "Settings":
        if self.default_select_limit > self.max_select_limit:
            raise ValueError("DEFAULT_SELECT_LIMIT must be less than or equal to MAX_SELECT_LIMIT.")
        if self.max_select_limit > self.export_max_rows:
            raise ValueError("MAX_SELECT_LIMIT must be less than or equal to EXPORT_MAX_ROWS.")
        if self.pool_min_size > self.pool_max_size:
            raise ValueError("POOL_MIN_SIZE must be less than or equal to POOL_MAX_SIZE.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings(
        app_name=os.getenv("APP_NAME", "AI DB Client API"),
        default_select_limit=int(os.getenv("DEFAULT_SELECT_LIMIT", "100")),
        max_select_limit=int(os.getenv("MAX_SELECT_LIMIT", "1000")),
        postgres_connect_timeout_seconds=float(
            os.getenv("POSTGRES_CONNECT_TIMEOUT_SECONDS", "5")
        ),
        postgres_command_timeout_seconds=float(
            os.getenv("POSTGRES_COMMAND_TIMEOUT_SECONDS", "10")
        ),
        oracle_connect_timeout_seconds=float(
            os.getenv("ORACLE_CONNECT_TIMEOUT_SECONDS", "5")
        ),
        oracle_call_timeout_seconds=float(
            os.getenv("ORACLE_CALL_TIMEOUT_SECONDS", "10")
        ),
        pool_min_size=int(os.getenv("POOL_MIN_SIZE", "1")),
        pool_max_size=int(os.getenv("POOL_MAX_SIZE", "5")),
        profiles_sqlite_path=Path(
            os.getenv("PROFILES_SQLITE_PATH", str(DEFAULT_PROFILES_SQLITE_PATH))
        ),
        export_max_rows=int(os.getenv("EXPORT_MAX_ROWS", "100000")),
        export_retention_seconds=int(os.getenv("EXPORT_RETENTION_SECONDS", "3600")),
        export_temp_dir=Path(
            os.getenv("EXPORT_TEMP_DIR", str(DEFAULT_EXPORT_TEMP_DIR))
        ),
        openai_api_key=os.getenv("OPENAI_API_KEY") or None,
        openai_model=os.getenv("OPENAI_MODEL", "gpt-5-mini"),
        openai_timeout_seconds=float(os.getenv("OPENAI_TIMEOUT_SECONDS", "30")),
        openai_base_url=os.getenv("OPENAI_BASE_URL") or None,
        cors_origins=[
            origin.strip()
            for origin in os.getenv(
                "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
            ).split(",")
            if origin.strip()
        ],
    )
