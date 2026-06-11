import inspect

from openai import AsyncOpenAI

from db_client_api.core.config import Settings


class OpenAIClientManager:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: AsyncOpenAI | None = None

    def get_client(self) -> AsyncOpenAI:
        if self._client is None:
            client_options = {
                "api_key": self._settings.openai_api_key.get_secret_value()
                if self._settings.openai_api_key is not None
                else None,
                "timeout": self._settings.openai_timeout_seconds,
            }
            if self._settings.openai_base_url:
                client_options["base_url"] = self._settings.openai_base_url

            self._client = AsyncOpenAI(**client_options)

        return self._client

    async def close(self) -> None:
        if self._client is None:
            return

        result = self._client.close()
        if inspect.isawaitable(result):
            await result
        self._client = None

