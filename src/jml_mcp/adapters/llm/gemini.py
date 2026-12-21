# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from jml_mcp.core.entities.usage import TokenUsage
from jml_mcp.core.interfaces.llm import LLMClient, LLMError


class GeminiClient(LLMClient):
    """Gemini through the official SDK, asking for JSON that matches a Pydantic schema.

    Gemini enforces only part of a JSON schema, so the answer is always validated here again.
    Errors carry the HTTP status or a short reason, never the prompt or the answer.
    """

    def __init__(
        self,
        model: str,
        api_key: str = "",
        timeout_seconds: float = 60.0,
        client: genai.Client | None = None,
    ) -> None:
        self._model = model
        self._timeout_ms = int(timeout_seconds * 1000)
        self._client = client or genai.Client(api_key=api_key)
        self._usage = TokenUsage()

    @property
    def usage(self) -> TokenUsage:
        return self._usage

    def _count(self, response: types.GenerateContentResponse) -> None:
        """Thinking tokens are billed as output, so they are added to it."""
        meta = response.usage_metadata
        answer = (
            (meta.candidates_token_count or 0) + (meta.thoughts_token_count or 0) if meta else 0
        )
        prompt = (meta.prompt_token_count or 0) if meta else 0
        self._usage = self._usage.plus(
            TokenUsage(calls=1, input_tokens=prompt, output_tokens=answer)
        )

    async def generate[T: BaseModel](self, system: str, user: str, schema: type[T]) -> T:
        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=0,
            response_mime_type="application/json",
            response_json_schema=schema.model_json_schema(),
            http_options=types.HttpOptions(timeout=self._timeout_ms),
        )
        try:
            response = await self._client.aio.models.generate_content(
                model=self._model, contents=user, config=config
            )
        except errors.APIError as exc:
            raise LLMError(f"gemini request failed with status {exc.code}") from None
        self._count(response)
        text = response.text
        if not text:
            raise LLMError("gemini returned an empty answer")
        try:
            return schema.model_validate_json(text)
        except ValidationError:
            raise LLMError("gemini answer did not match the schema") from None
