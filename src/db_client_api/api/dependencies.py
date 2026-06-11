from fastapi import Request

from db_client_api.ai.index_recommender import AIIndexRecommender
from db_client_api.ai.plan_analyzer import AIPlanAnalyzer
from db_client_api.ai.sql_error_analyzer import AISQLErrorAnalyzer
from db_client_api.ai.sql_generator import AISQLGenerator
from db_client_api.core.config import Settings
from db_client_api.db.pool import PoolManager
from db_client_api.services.export_job_manager import ExportJobManager
from db_client_api.services.favorite_query_store import FavoriteQueryStore
from db_client_api.services.profile_store import ProfileStore
from db_client_api.services.query_history_store import QueryHistoryStore


def get_pool_manager(request: Request) -> PoolManager:
    return request.app.state.pool_manager


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_profile_store(request: Request) -> ProfileStore:
    return request.app.state.profile_store


def get_favorite_query_store(request: Request) -> FavoriteQueryStore:
    return request.app.state.favorite_query_store


def get_query_history_store(request: Request) -> QueryHistoryStore:
    return request.app.state.query_history_store


def get_export_job_manager(request: Request) -> ExportJobManager:
    return request.app.state.export_job_manager


def get_ai_sql_generator(request: Request) -> AISQLGenerator:
    if hasattr(request.app.state, "ai_sql_generator"):
        return request.app.state.ai_sql_generator

    return AISQLGenerator(
        settings=request.app.state.settings,
        client_manager=request.app.state.openai_client_manager,
    )


def get_ai_plan_analyzer(request: Request) -> AIPlanAnalyzer:
    if hasattr(request.app.state, "ai_plan_analyzer"):
        return request.app.state.ai_plan_analyzer

    return AIPlanAnalyzer(
        settings=request.app.state.settings,
        client_manager=request.app.state.openai_client_manager,
    )


def get_ai_index_recommender(request: Request) -> AIIndexRecommender:
    if hasattr(request.app.state, "ai_index_recommender"):
        return request.app.state.ai_index_recommender

    return AIIndexRecommender(
        settings=request.app.state.settings,
        client_manager=request.app.state.openai_client_manager,
    )


def get_ai_sql_error_analyzer(request: Request) -> AISQLErrorAnalyzer:
    if hasattr(request.app.state, "ai_sql_error_analyzer"):
        return request.app.state.ai_sql_error_analyzer

    return AISQLErrorAnalyzer(
        settings=request.app.state.settings,
        client_manager=request.app.state.openai_client_manager,
    )
