from openai import APIConnectionError, APIStatusError, APITimeoutError

from db_client_api.ai.client import OpenAIClientManager
from db_client_api.ai.prompt_builder import build_ai_index_recommendation_messages
from db_client_api.core.config import Settings
from db_client_api.schemas.ai import RecommendIndexesRequest, RecommendIndexesResponse


class AIIndexRecommendationError(Exception):
    """Base exception for AI index recommendation failures."""


class AIIndexRecommendationConfigurationError(AIIndexRecommendationError):
    """Raised when AI index recommendation is not configured."""


class AIIndexRecommendationUpstreamError(AIIndexRecommendationError):
    """Raised when the upstream OpenAI request fails."""


class AIIndexRecommendationRefusalError(AIIndexRecommendationError):
    """Raised when the model does not return a usable recommendation result."""


class AIIndexRecommender:
    def __init__(self, settings: Settings, client_manager: OpenAIClientManager) -> None:
        self._settings = settings
        self._client_manager = client_manager

    async def recommend_indexes(
        self,
        payload: RecommendIndexesRequest,
    ) -> RecommendIndexesResponse:
        if self._settings.openai_api_key is None:
            raise AIIndexRecommendationConfigurationError(
                "AI index recommendation is not configured. Set OPENAI_API_KEY in the backend environment."
            )

        client = self._client_manager.get_client()

        try:
            response = await client.responses.parse(
                model=self._settings.openai_model,
                input=build_ai_index_recommendation_messages(payload),
                text_format=RecommendIndexesResponse,
            )
        except APITimeoutError as exc:
            raise AIIndexRecommendationUpstreamError("The OpenAI request timed out.") from exc
        except APIConnectionError as exc:
            raise AIIndexRecommendationUpstreamError("The OpenAI API could not be reached.") from exc
        except APIStatusError as exc:
            raise AIIndexRecommendationUpstreamError(
                f"OpenAI API request failed with status {exc.status_code}."
            ) from exc

        recommended = response.output_parsed
        if recommended is None:
            raise AIIndexRecommendationRefusalError(
                "The model did not return a structured index recommendation."
            )

        return recommended
