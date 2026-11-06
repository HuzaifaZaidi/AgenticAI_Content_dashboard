"""DeepSeek implementation of the AI provider.

Uses the OpenAI-compatible SDK. The API key is read from configuration and is
never included in errors or logs.
"""

from __future__ import annotations

import json

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI

from dashboard.ai.provider import (
    AIProviderError,
    AIResponseError,
    AIResult,
    AITimeoutError,
)


class DeepSeekProvider:
    def __init__(
        self,
        *,
        api_key: str | None,
        base_url: str,
        model: str,
        timeout_seconds: float = 60.0,
        client=None,
    ) -> None:
        if client is None and not api_key:
            raise ValueError("DEEPSEEK_API_KEY is not configured")
        self._model = model
        self._client = client or OpenAI(
            api_key=api_key, base_url=base_url, timeout=timeout_seconds
        )

    def complete_json(self, *, system: str, user: str) -> AIResult:
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                response_format={"type": "json_object"},
                temperature=0.2,
            )
        except APITimeoutError as exc:
            raise AITimeoutError("The model did not respond in time.") from exc
        except APIConnectionError as exc:
            raise AIProviderError("Could not reach the model provider.") from exc
        except APIStatusError as exc:
            raise AIProviderError(
                f"The model provider returned status {exc.status_code}."
            ) from exc

        content = response.choices[0].message.content if response.choices else None
        if not content:
            raise AIResponseError("The model returned an empty response.")

        try:
            data = json.loads(content)
        except json.JSONDecodeError as exc:
            raise AIResponseError("The model response was not valid JSON.") from exc

        if not isinstance(data, dict):
            raise AIResponseError("The model response was not a JSON object.")

        usage = getattr(response, "usage", None)
        return AIResult(
            data=data,
            model=getattr(response, "model", None) or self._model,
            tokens_in=getattr(usage, "prompt_tokens", None),
            tokens_out=getattr(usage, "completion_tokens", None),
        )
