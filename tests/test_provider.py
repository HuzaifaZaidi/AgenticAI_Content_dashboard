from types import SimpleNamespace

import httpx2
import pytest
from openai import APITimeoutError

from dashboard.ai.deepseek import DeepSeekProvider
from dashboard.ai.provider import AIProviderError, AIResponseError, AIResult, AITimeoutError


class FakeProvider:
    def __init__(self, result: AIResult | None = None, error: Exception | None = None):
        self._result = result
        self._error = error
        self.calls: list[tuple[str, str]] = []

    def complete_json(self, *, system: str, user: str) -> AIResult:
        self.calls.append((system, user))
        if self._error:
            raise self._error
        assert self._result is not None
        return self._result


def stub_client(content: str | None, *, raises: Exception | None = None):
    def create(**kwargs):
        if raises:
            raise raises
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
            model="deepseek-flash",
            usage=SimpleNamespace(prompt_tokens=120, completion_tokens=45),
        )

    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


def make_provider(client) -> DeepSeekProvider:
    return DeepSeekProvider(
        api_key=None,
        base_url="https://api.deepseek.com",
        model="deepseek-flash",
        client=client,
    )


def test_fake_provider_returns_result_and_records_prompt():
    fake = FakeProvider(AIResult(data={"ok": True}, model="fake"))

    result = fake.complete_json(system="sys", user="usr")

    assert result.data == {"ok": True}
    assert fake.calls == [("sys", "usr")]


def test_deepseek_parses_json_and_usage():
    provider = make_provider(stub_client('{"questions": []}'))

    result = provider.complete_json(system="sys", user="usr")

    assert result.data == {"questions": []}
    assert result.model == "deepseek-flash"
    assert (result.tokens_in, result.tokens_out) == (120, 45)


def test_invalid_json_raises_response_error():
    provider = make_provider(stub_client("not json"))

    with pytest.raises(AIResponseError):
        provider.complete_json(system="sys", user="usr")


def test_empty_content_raises_response_error():
    provider = make_provider(stub_client(None))

    with pytest.raises(AIResponseError):
        provider.complete_json(system="sys", user="usr")


def test_timeout_is_mapped_to_provider_error():
    request = httpx2.Request("POST", "https://api.deepseek.com/chat/completions")
    provider = make_provider(stub_client("{}", raises=APITimeoutError(request=request)))

    with pytest.raises(AITimeoutError):
        provider.complete_json(system="sys", user="usr")


def test_missing_key_is_rejected_without_a_client():
    with pytest.raises(ValueError, match="DEEPSEEK_API_KEY"):
        DeepSeekProvider(
            api_key=None,
            base_url="https://api.deepseek.com",
            model="deepseek-flash",
        )
