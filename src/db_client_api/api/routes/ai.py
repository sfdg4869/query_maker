from fastapi import APIRouter, Depends, HTTPException, status

from db_client_api.api.dependencies import (
    get_ai_index_recommender,
    get_ai_plan_analyzer,
    get_ai_sql_error_analyzer,
    get_ai_sql_generator,
)
from db_client_api.ai.index_recommender import (
    AIIndexRecommendationConfigurationError,
    AIIndexRecommender,
    AIIndexRecommendationRefusalError,
    AIIndexRecommendationUpstreamError,
)
from db_client_api.ai.plan_analyzer import (
    AIPlanAnalysisConfigurationError,
    AIPlanAnalyzer,
    AIPlanAnalysisRefusalError,
    AIPlanAnalysisUpstreamError,
)
from db_client_api.ai.sql_error_analyzer import (
    AISQLErrorAnalysisConfigurationError,
    AISQLErrorAnalysisRefusalError,
    AISQLErrorAnalysisUpstreamError,
    AISQLErrorAnalyzer,
)
from db_client_api.ai.sql_generator import (
    AISQLConfigurationError,
    AISQLGenerator,
    AISQLRefusalError,
    AISQLUpstreamError,
    AISQLValidationError,
)
from db_client_api.schemas.ai import (
    AnalyzePlanRequest,
    AnalyzePlanResponse,
    AnalyzeSQLErrorRequest,
    AnalyzeSQLErrorResponse,
    GenerateSQLRequest,
    GenerateSQLResponse,
    RecommendIndexesRequest,
    RecommendIndexesResponse,
)

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/generate-sql", response_model=GenerateSQLResponse)
async def generate_sql(
    payload: GenerateSQLRequest,
    generator: AISQLGenerator = Depends(get_ai_sql_generator),
) -> GenerateSQLResponse:
    try:
        return await generator.generate_sql(payload)
    except AISQLConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except AISQLValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": "Generated SQL failed safety validation.", "errors": exc.errors},
        ) from exc
    except AISQLRefusalError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except AISQLUpstreamError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/analyze-plan", response_model=AnalyzePlanResponse)
async def analyze_plan(
    payload: AnalyzePlanRequest,
    analyzer: AIPlanAnalyzer = Depends(get_ai_plan_analyzer),
) -> AnalyzePlanResponse:
    try:
        return await analyzer.analyze_plan(payload)
    except AIPlanAnalysisConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except AIPlanAnalysisRefusalError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except AIPlanAnalysisUpstreamError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/recommend-indexes", response_model=RecommendIndexesResponse)
async def recommend_indexes(
    payload: RecommendIndexesRequest,
    recommender: AIIndexRecommender = Depends(get_ai_index_recommender),
) -> RecommendIndexesResponse:
    try:
        return await recommender.recommend_indexes(payload)
    except AIIndexRecommendationConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except AIIndexRecommendationRefusalError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except AIIndexRecommendationUpstreamError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/analyze-sql-error", response_model=AnalyzeSQLErrorResponse)
async def analyze_sql_error(
    payload: AnalyzeSQLErrorRequest,
    analyzer: AISQLErrorAnalyzer = Depends(get_ai_sql_error_analyzer),
) -> AnalyzeSQLErrorResponse:
    try:
        return await analyzer.analyze_sql_error(payload)
    except AISQLErrorAnalysisConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except AISQLErrorAnalysisRefusalError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except AISQLErrorAnalysisUpstreamError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
