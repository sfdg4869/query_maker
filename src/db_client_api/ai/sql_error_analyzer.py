from openai import APIConnectionError, APIStatusError, APITimeoutError

from db_client_api.ai.client import OpenAIClientManager
from db_client_api.ai.prompt_builder import build_ai_sql_error_analysis_messages
from db_client_api.core.config import Settings
from db_client_api.schemas.ai import AnalyzeSQLErrorRequest, AnalyzeSQLErrorResponse
from db_client_api.services.sql_safety import SQLValidationError, validate_select_sql


class AISQLErrorAnalyzerError(Exception):
    """Base exception for AI SQL error analysis failures."""


class AISQLErrorAnalysisConfigurationError(AISQLErrorAnalyzerError):
    """Raised when AI SQL error analysis is not configured."""


class AISQLErrorAnalysisUpstreamError(AISQLErrorAnalyzerError):
    """Raised when the upstream OpenAI request fails."""


class AISQLErrorAnalysisRefusalError(AISQLErrorAnalyzerError):
    """Raised when the model does not return a usable analysis result."""


class AISQLErrorAnalyzer:
    def __init__(self, settings: Settings, client_manager: OpenAIClientManager) -> None:
        self._settings = settings
        self._client_manager = client_manager

    def _normalize_fixed_sql(
        self,
        payload: AnalyzeSQLErrorRequest,
        analyzed: AnalyzeSQLErrorResponse,
    ) -> AnalyzeSQLErrorResponse:
        if analyzed.fixed_sql is None:
            return analyzed

        candidate_sql = analyzed.fixed_sql.strip()
        if not candidate_sql:
            return analyzed.model_copy(update={"fixed_sql": None})

        try:
            validated = validate_select_sql(
                candidate_sql,
                db_type=payload.db_type,
                default_limit=self._settings.default_select_limit,
                max_limit=self._settings.max_select_limit,
            )
        except SQLValidationError:
            validator_note = (
                " The AI-suggested SQL was withheld because it failed the backend safety validator."
            )
            caution = analyzed.caution
            if validator_note.strip() not in caution:
                caution = f"{caution.rstrip()}{validator_note}"
            return analyzed.model_copy(
                update={
                    "fixed_sql": None,
                    "caution": caution,
                }
            )

        return analyzed.model_copy(update={"fixed_sql": validated.normalized_sql})

    async def analyze_sql_error(
        self,
        payload: AnalyzeSQLErrorRequest,
    ) -> AnalyzeSQLErrorResponse:
        if self._settings.openai_api_key is None:
            raise AISQLErrorAnalysisConfigurationError(
                "AI SQL error analysis is not configured. Set OPENAI_API_KEY in the backend environment."
            )

        client = self._client_manager.get_client()

        try:
            response = await client.responses.parse(
                model=self._settings.openai_model,
                input=build_ai_sql_error_analysis_messages(payload),
                text_format=AnalyzeSQLErrorResponse,
            )
        except APITimeoutError as exc:
            raise AISQLErrorAnalysisUpstreamError("The OpenAI request timed out.") from exc
        except APIConnectionError as exc:
            raise AISQLErrorAnalysisUpstreamError("The OpenAI API could not be reached.") from exc
        except APIStatusError as exc:
            raise AISQLErrorAnalysisUpstreamError(
                f"OpenAI API request failed with status {exc.status_code}."
            ) from exc

        analyzed = response.output_parsed
        if analyzed is None:
            raise AISQLErrorAnalysisRefusalError(
                "The model did not return a structured SQL error analysis."
            )

        return self._normalize_fixed_sql(payload, analyzed)
