from openai import APIConnectionError, APIStatusError, APITimeoutError

from db_client_api.ai.client import OpenAIClientManager
from db_client_api.ai.prompt_builder import build_ai_plan_analysis_messages
from db_client_api.core.config import Settings
from db_client_api.schemas.ai import AnalyzePlanRequest, AnalyzePlanResponse


class AIPlanAnalyzerError(Exception):
    """Base exception for AI execution-plan analysis failures."""


class AIPlanAnalysisConfigurationError(AIPlanAnalyzerError):
    """Raised when AI plan analysis is not configured."""


class AIPlanAnalysisUpstreamError(AIPlanAnalyzerError):
    """Raised when the upstream OpenAI request fails."""


class AIPlanAnalysisRefusalError(AIPlanAnalyzerError):
    """Raised when the model does not return a usable analysis result."""


class AIPlanAnalyzer:
    def __init__(self, settings: Settings, client_manager: OpenAIClientManager) -> None:
        self._settings = settings
        self._client_manager = client_manager

    async def analyze_plan(self, payload: AnalyzePlanRequest) -> AnalyzePlanResponse:
        if self._settings.openai_api_key is None:
            raise AIPlanAnalysisConfigurationError(
                "AI execution-plan analysis is not configured. Set OPENAI_API_KEY in the backend environment."
            )

        client = self._client_manager.get_client()

        try:
            response = await client.responses.parse(
                model=self._settings.openai_model,
                input=build_ai_plan_analysis_messages(payload),
                text_format=AnalyzePlanResponse,
            )
        except APITimeoutError as exc:
            raise AIPlanAnalysisUpstreamError("The OpenAI request timed out.") from exc
        except APIConnectionError as exc:
            raise AIPlanAnalysisUpstreamError("The OpenAI API could not be reached.") from exc
        except APIStatusError as exc:
            raise AIPlanAnalysisUpstreamError(
                f"OpenAI API request failed with status {exc.status_code}."
            ) from exc

        analyzed = response.output_parsed
        if analyzed is None:
            raise AIPlanAnalysisRefusalError(
                "The model did not return a structured execution-plan analysis."
            )

        return analyzed
