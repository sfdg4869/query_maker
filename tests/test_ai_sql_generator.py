import pytest

from db_client_api.ai.sql_generator import AISQLGenerator, AISQLValidationError
from db_client_api.core.config import Settings
from db_client_api.schemas.ai import GenerateSQLRequest, GenerateSQLResponse


class FakeParsedResponse:
    def __init__(self, output_parsed: GenerateSQLResponse | None) -> None:
        self.output_parsed = output_parsed


class FakeResponsesAPI:
    def __init__(self, generated_response: GenerateSQLResponse) -> None:
        self.generated_response = generated_response
        self.last_kwargs: dict | None = None

    async def parse(self, **kwargs) -> FakeParsedResponse:
        self.last_kwargs = kwargs
        return FakeParsedResponse(self.generated_response)


class FakeOpenAIClient:
    def __init__(self, generated_response: GenerateSQLResponse) -> None:
        self.responses = FakeResponsesAPI(generated_response)


class FakeOpenAIClientManager:
    def __init__(self, generated_response: GenerateSQLResponse) -> None:
        self.client = FakeOpenAIClient(generated_response)

    def get_client(self) -> FakeOpenAIClient:
        return self.client


def build_settings() -> Settings:
    return Settings(
        openai_api_key="test-key",
        openai_model="gpt-5-mini",
    )


def build_request(database_type: str = "postgresql", dialect: str = "PostgreSQL") -> GenerateSQLRequest:
    return GenerateSQLRequest(
        request="List customer emails",
        metadata_text="customers(id uuid, email text, created_at timestamptz)",
        database_type=database_type,
        dialect=dialect,
    )


@pytest.mark.asyncio
async def test_ai_sql_generator_applies_validator_limit_to_generated_postgresql_select() -> None:
    generator = AISQLGenerator(
        settings=build_settings(),
        client_manager=FakeOpenAIClientManager(
            GenerateSQLResponse(
                sql="SELECT id, email FROM customers",
                explanation="Lists customer identifiers and emails.",
                assumptions=[],
            )
        ),
    )

    response = await generator.generate_sql(build_request())

    assert response.sql == "SELECT id, email FROM customers LIMIT 100"
    assert response.explanation == "Lists customer identifiers and emails."


@pytest.mark.asyncio
async def test_ai_sql_generator_applies_validator_fetch_to_generated_oracle_select() -> None:
    generator = AISQLGenerator(
        settings=build_settings(),
        client_manager=FakeOpenAIClientManager(
            GenerateSQLResponse(
                sql="SELECT customer_id, email FROM customers",
                explanation="Lists customer identifiers and emails.",
                assumptions=[],
            )
        ),
    )

    response = await generator.generate_sql(build_request(database_type="oracle", dialect="Oracle"))

    assert response.sql == "SELECT customer_id, email FROM customers FETCH FIRST 100 ROWS ONLY"


@pytest.mark.asyncio
async def test_ai_sql_generator_blocks_dangerous_generated_sql() -> None:
    generator = AISQLGenerator(
        settings=build_settings(),
        client_manager=FakeOpenAIClientManager(
            GenerateSQLResponse(
                sql="DELETE FROM customers",
                explanation="Deletes customers.",
                assumptions=["This is only for cleanup."],
            )
        ),
    )

    with pytest.raises(AISQLValidationError) as exc_info:
        await generator.generate_sql(build_request())

    assert "Blocked SQL keyword(s): DELETE" in exc_info.value.errors


@pytest.mark.asyncio
async def test_ai_sql_generator_blocks_oracle_limit_syntax() -> None:
    generator = AISQLGenerator(
        settings=build_settings(),
        client_manager=FakeOpenAIClientManager(
            GenerateSQLResponse(
                sql="SELECT * FROM customers LIMIT 10",
                explanation="Lists customers.",
                assumptions=[],
            )
        ),
    )

    with pytest.raises(AISQLValidationError) as exc_info:
        await generator.generate_sql(build_request(database_type="oracle", dialect="Oracle"))

    assert exc_info.value.errors == [
        "Oracle queries must use FETCH FIRST <n> ROWS ONLY instead of LIMIT."
    ]
