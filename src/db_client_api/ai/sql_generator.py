from openai import APIConnectionError, APIStatusError, APITimeoutError

from db_client_api.ai.client import OpenAIClientManager
from db_client_api.ai.prompt_builder import build_ai_sql_messages
from db_client_api.core.config import Settings
from db_client_api.schemas.ai import GenerateSQLRequest, GenerateSQLResponse
from db_client_api.services.sql_safety import SQLValidationError, validate_select_sql


class AISQLGeneratorError(Exception):
    """Base exception for AI SQL generation failures."""


class AISQLConfigurationError(AISQLGeneratorError):
    """Raised when AI SQL generation is not configured."""


class AISQLUpstreamError(AISQLGeneratorError):
    """Raised when the upstream OpenAI request fails."""


class AISQLRefusalError(AISQLGeneratorError):
    """Raised when the model does not return a usable SQL result."""


class AISQLValidationError(AISQLGeneratorError):
    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("; ".join(errors))


class AISQLGenerator:
    def __init__(self, settings: Settings, client_manager: OpenAIClientManager) -> None:
        self._settings = settings
        self._client_manager = client_manager

    async def generate_sql(self, payload: GenerateSQLRequest) -> GenerateSQLResponse:
        if self._settings.openai_api_key is None:
            raise AISQLConfigurationError(
                "AI SQL generation is not configured. Set OPENAI_API_KEY in the backend environment."
            )

        client = self._client_manager.get_client()

        try:
            response = await client.responses.parse(
                model=self._settings.openai_model,
                input=build_ai_sql_messages(payload),
                text_format=GenerateSQLResponse,
            )
        except APITimeoutError as exc:
            raise AISQLUpstreamError("The OpenAI request timed out.") from exc
        except APIConnectionError as exc:
            raise AISQLUpstreamError("The OpenAI API could not be reached.") from exc
        except APIStatusError as exc:
            raise AISQLUpstreamError(f"OpenAI API request failed with status {exc.status_code}.") from exc

        generated = response.output_parsed
        if generated is None:
            raise AISQLRefusalError("The model did not return a structured SQL result.")

        try:
            validated = validate_select_sql(
                generated.sql,
                db_type=payload.database_type,
                default_limit=self._settings.default_select_limit,
                max_limit=self._settings.max_select_limit,
            )
        except SQLValidationError as exc:
            raise AISQLValidationError(exc.errors) from exc

        return GenerateSQLResponse(
            sql=validated.normalized_sql,
            explanation=generated.explanation,
            assumptions=generated.assumptions,
        )
