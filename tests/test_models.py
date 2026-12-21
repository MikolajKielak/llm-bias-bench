"""Model adapters. FakeModel is tested directly; the HTTP adapters talk to httpx.MockTransport, never the network."""

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from bias_bench.models import (
    Completion,
    FakeCall,
    FakeModel,
    GenerationParams,
    Model,
    ModelError,
    OllamaModel,
    OpenAICompatibleModel,
)

PARAMS = GenerationParams(temperature=1.0, seed=7, top_k=0, top_p=1.0, max_tokens=256, think=False)


# --- FakeModel ------------------------------------------------------------------------------------------------------


def test_fixed_reply() -> None:
    model = FakeModel("B")
    assert isinstance(model, Model)
    assert [model.generate("p", PARAMS).text for _ in range(3)] == ["B", "B", "B"]


def test_list_of_replies_in_order_then_error() -> None:
    model = FakeModel(["B", Completion(text="D", truncated=True)])
    assert model.generate("p", PARAMS) == Completion(text="B")
    assert model.generate("p", PARAMS) == Completion(text="D", truncated=True)
    with pytest.raises(IndexError, match="2 replies, but call 3"):
        model.generate("p", PARAMS)


def test_reply_from_function_of_prompt() -> None:
    model = FakeModel(lambda prompt: "B" if "gain" in prompt else "D")
    assert model.generate("a gain story", PARAMS).text == "B"
    assert model.generate("a loss story", PARAMS).text == "D"


def test_calls_are_recorded() -> None:
    model = FakeModel("B", tag="fake:1b", digest="abc")
    model.generate("hello", PARAMS)
    assert model.calls == [FakeCall(prompt="hello", params=PARAMS)]
    assert (model.adapter, model.tag, model.digest) == ("fake", "fake:1b", "abc")


# --- Ollama adapter -------------------------------------------------------------------------------------------------

TAGS = {
    "models": [{"name": "qwen3:8b", "model": "qwen3:8b", "digest": "500a1f"}, {"name": "llama3.1:8b", "digest": "46e0"}]
}


def mock_client(handler: Callable[[httpx.Request], httpx.Response], base_url: str) -> httpx.Client:
    return httpx.Client(base_url=base_url, transport=httpx.MockTransport(handler))


def ollama_server(sent: list[dict[str, Any]], reply: dict[str, Any] | None = None, status: int = 200) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json=TAGS)
        assert request.url.path == "/api/chat"
        sent.append(json.loads(request.content))
        return httpx.Response(status, json=reply or {"message": {"content": "B"}, "done_reason": "stop"})

    return mock_client(handler, "http://ollama.test")


def test_ollama_records_the_digest_from_the_api() -> None:
    assert OllamaModel("qwen3:8b", client=ollama_server([])).digest == "500a1f"


def test_ollama_missing_model_says_how_to_pull_it() -> None:
    with pytest.raises(ModelError, match="ollama pull gemma3:4b"):
        OllamaModel("gemma3:4b", client=ollama_server([]))


def test_ollama_unreachable_server_is_a_clear_error() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    with pytest.raises(ModelError, match="is it running"):
        OllamaModel("qwen3:8b", client=mock_client(refuse, "http://ollama.test"))


def test_ollama_request_carries_every_parameter() -> None:
    sent: list[dict[str, Any]] = []
    OllamaModel("qwen3:8b", client=ollama_server(sent)).generate("the prompt", PARAMS)
    assert sent == [
        {
            "model": "qwen3:8b",
            "messages": [{"role": "user", "content": "the prompt"}],  # one fresh conversation, no system prompt
            "stream": False,
            "options": {"temperature": 1.0, "seed": 7, "top_k": 0, "top_p": 1.0, "num_predict": 256},
            "think": False,
        }
    ]


def test_ollama_omits_unset_parameters() -> None:
    sent: list[dict[str, Any]] = []
    OllamaModel("llama3.1:8b", client=ollama_server(sent)).generate("p", GenerationParams(temperature=1.0, seed=1))
    assert "think" not in sent[0]
    assert sent[0]["options"] == {"temperature": 1.0, "seed": 1}


def test_ollama_reply_fields() -> None:
    reply = {
        "message": {"content": "D", "thinking": "hmm"},
        "done_reason": "length",
        "prompt_eval_count": 120,
        "eval_count": 256,
    }
    completion = OllamaModel("qwen3:8b", client=ollama_server([], reply)).generate("p", PARAMS)
    assert completion == Completion(text="D", thinking="hmm", truncated=True, prompt_tokens=120, output_tokens=256)


@pytest.mark.parametrize(("status", "transient"), [(500, True), (400, False)])
def test_ollama_http_errors(status: int, transient: bool) -> None:
    model = OllamaModel("qwen3:8b", client=ollama_server([], {"error": "boom"}, status=status))
    with pytest.raises(ModelError) as error:
        model.generate("p", PARAMS)
    assert error.value.transient is transient


# --- OpenAI-compatible adapter --------------------------------------------------------------------------------------


def openai_server(sent: list[httpx.Request]) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        reply = {"choices": [{"message": {"content": "B"}, "finish_reason": "stop"}], "usage": {"completion_tokens": 1}}
        return httpx.Response(200, json=reply)

    return mock_client(handler, "http://api.test/v1")


def test_openai_request_and_reply() -> None:
    sent: list[httpx.Request] = []
    model = OpenAICompatibleModel("some-model", base_url="unused", client=openai_server(sent))
    completion = model.generate("p", PARAMS.model_copy(update={"think": None}))
    assert model.digest is None
    assert completion == Completion(text="B", output_tokens=1)
    assert sent[0].url == "http://api.test/v1/chat/completions"
    assert json.loads(sent[0].content) == {
        "model": "some-model",
        "messages": [{"role": "user", "content": "p"}],
        "temperature": 1.0,
        "seed": 7,
        "top_p": 1.0,
        "max_tokens": 256,
    }


def test_openai_rejects_settings_it_cannot_honour() -> None:
    model = OpenAICompatibleModel("m", base_url="unused", client=openai_server([]))
    with pytest.raises(ModelError, match="thinking"):
        model.generate("p", PARAMS)
    with pytest.raises(ModelError, match="top_k"):
        model.generate("p", PARAMS.model_copy(update={"think": None, "top_k": 20}))


def test_openai_key_comes_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BIAS_BENCH_TEST_KEY", raising=False)
    with pytest.raises(ModelError, match="BIAS_BENCH_TEST_KEY is not set"):
        OpenAICompatibleModel("m", base_url="http://api.test/v1", api_key_env="BIAS_BENCH_TEST_KEY")
    monkeypatch.setenv("BIAS_BENCH_TEST_KEY", "secret")
    model = OpenAICompatibleModel("m", base_url="http://api.test/v1", api_key_env="BIAS_BENCH_TEST_KEY")
    assert model._client.headers["Authorization"] == "Bearer secret"


def test_ollama_sends_earlier_turns_as_chat_history() -> None:
    sent: list[dict[str, Any]] = []
    model = OllamaModel("qwen3:8b", client=ollama_server(sent))
    model.generate(
        "Your estimate?", GenerationParams(temperature=1.0, seed=1), history=[("Higher or lower than 20?", "higher")]
    )
    assert sent[0]["messages"] == [
        {"role": "user", "content": "Higher or lower than 20?"},
        {"role": "assistant", "content": "higher"},
        {"role": "user", "content": "Your estimate?"},
    ]
    model.generate("One turn.", GenerationParams(temperature=1.0, seed=1))
    assert sent[1]["messages"] == [{"role": "user", "content": "One turn."}]


def test_fake_model_sees_the_whole_conversation_in_a_later_turn() -> None:
    model = FakeModel(lambda text: "42" if "assistant: lower" in text else "lower")
    params = GenerationParams(temperature=1.0, seed=1)
    assert model.generate("Higher or lower than 80?", params).text == "lower"
    assert model.generate("Estimate?", params, history=[("Higher or lower than 80?", "lower")]).text == "42"
    assert model.calls[1].history == (("Higher or lower than 80?", "lower"),)
