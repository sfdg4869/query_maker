from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from db_client_api.ai.client import OpenAIClientManager
from db_client_api.api.routes.ai import router as ai_router
from db_client_api.api.routes.connections import router as connections_router
from db_client_api.api.routes.exports import router as exports_router
from db_client_api.api.routes.favorite_queries import router as favorite_queries_router
from db_client_api.api.routes.metadata import router as metadata_router
from db_client_api.api.routes.profiles import router as profiles_router
from db_client_api.api.routes.query_history import router as query_history_router
from db_client_api.api.routes.query import router as query_router
from db_client_api.core.config import get_settings
from db_client_api.core.security import install_sensitive_data_logging_filter
from db_client_api.db.pool import PoolManager
from db_client_api.services.export_job_manager import ExportJobManager
from db_client_api.services.favorite_query_store import FavoriteQueryStore
from db_client_api.services.profile_store import ProfileStore
from db_client_api.services.query_history_store import QueryHistoryStore


def create_app() -> FastAPI:
    install_sensitive_data_logging_filter()
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings
        app.state.pool_manager = PoolManager(settings)
        app.state.profile_store = ProfileStore(settings.profiles_sqlite_path)
        app.state.favorite_query_store = FavoriteQueryStore(settings.profiles_sqlite_path)
        app.state.query_history_store = QueryHistoryStore(settings.profiles_sqlite_path)
        app.state.openai_client_manager = OpenAIClientManager(settings)
        app.state.export_job_manager = ExportJobManager(settings, app.state.pool_manager)
        await app.state.profile_store.initialize()
        await app.state.favorite_query_store.initialize()
        await app.state.query_history_store.initialize()
        yield
        await app.state.export_job_manager.close()
        await app.state.pool_manager.close_all()
        await app.state.openai_client_manager.close()

    app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(ai_router)
    app.include_router(connections_router)
    app.include_router(exports_router)
    app.include_router(favorite_queries_router)
    app.include_router(metadata_router)
    app.include_router(profiles_router)
    app.include_router(query_history_router)
    app.include_router(query_router)

    @app.get("/health")
    async def healthcheck() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
