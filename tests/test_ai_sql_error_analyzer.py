import pytest

from db_client_api.ai.sql_error_analyzer import AISQLErrorAnalyzer
from db_client_api.core.config import Settings
from db_client_api.schemas.ai import AnalyzeSQLErrorRequest, AnalyzeSQLErrorResponse


class FakeParsedResponse:
    def __init__(self, output_parsed: AnalyzeSQLErrorResponse | None) -> None:
        self.output_parsed = output_parsed


class FakeResponsesAPI:
    def __init__(self, analyzed_response: AnalyzeSQLErrorResponse) -> None:
        self.analyzed_response = analyzed_response
        self.last_kwargs: dict | None = None

    async def parse(self, **kwargs) -> FakeParsedResponse:
        self.last_kwargs = kwargs
        return FakeParsedResponse(self.analyzed_response)


class FakeOpenAIClient:
    def __init__(self, analyzed_response: AnalyzeSQLErrorResponse) -> None:
        self.responses = FakeResponsesAPI(analyzed_response)


class FakeOpenAIClientManager:
    def __init__(self, analyzed_response: AnalyzeSQLErrorResponse) -> None:
        self.client = FakeOpenAIClient(analyzed_response)

    def get_client(self) -> FakeOpenAIClient:
        return self.client


def build_settings() -> Settings:
    return Settings(
        openai_api_key="test-key",
        openai_model="gpt-5-mini",
    )


def build_request(database_type: str = "postgresql") -> AnalyzeSQLErrorRequest:
    return AnalyzeSQLErrorRequest(
        db_type=database_type,
        sql_text="SELECT customer_emial FROM customers",
        error_message='column "customer_emial" does not exist',
        relevant_table_metadata="customers(id uuid, customer_email text, created_at timestamptz)",
    )


@pytest.mark.asyncio
async def test_ai_sql_error_analyzer_returns_validated_fixed_sql() -> None:
    analyzer = AISQLErrorAnalyzer(
        settings=build_settings(),
        client_manager=FakeOpenAIClientManager(
            AnalyzeSQLErrorResponse(
                summary="The query references a misspelled column.",
                possible_causes=["The requested column name is misspelled."],
                suggested_fixes=["Replace the misspelled column name with the actual column name."],
                fixed_sql="SELECT customer_email FROM customers",
                caution="Review the suggested SQL manually before running it.",
            )
        ),
    )

    response = await analyzer.analyze_sql_error(build_request())

    assert response.fixed_sql == "SELECT customer_email FROM customers LIMIT 100"
    assert response.summary == "The query references a misspelled column."


@pytest.mark.asyncio
async def test_ai_sql_error_analyzer_withholds_unsafe_fixed_sql() -> None:
    analyzer = AISQLErrorAnalyzer(
        settings=build_settings(),
        client_manager=FakeOpenAIClientManager(
            AnalyzeSQLErrorResponse(
                summary="The query shape is unsafe.",
                possible_causes=["The generated fix attempts a write statement."],
                suggested_fixes=["Review the table and column names instead of applying write operations."],
                fixed_sql="DELETE FROM customers",
                caution="Review the suggested SQL manually before running it.",
            )
        ),
    )

    response = await analyzer.analyze_sql_error(build_request())

    assert response.fixed_sql is None
    assert response.caution.endswith(
        "The AI-suggested SQL was withheld because it failed the backend safety validator."
    )
