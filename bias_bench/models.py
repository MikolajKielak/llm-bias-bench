"""Model adapters. Every adapter has the same interface, so the runner doesn't care which model it talks to.

Each call is one fresh conversation: a single user message, and no system prompt beyond the model's default.
"""

import os
from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, ClassVar

import httpx
from pydantic import BaseModel, ConfigDict


class ModelError(Exception):
    """A model call failed. ``transient`` errors (network, timeouts, server errors) are worth retrying."""

    def __init__(self, message: str, *, transient: bool = False) -> None:
        super().__init__(message)
        self.transient = transient


class GenerationParams(BaseModel):
    """Everything that controls sampling. Recorded with every call, and part of the cache key."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    temperature: float
    seed: int
    top_k: int | None = None  # None = model default; 0 = off (full distribution)
    top_p: float | None = None  # None = model default; 1.0 = off
    max_tokens: int | None = None  # None = no cap
    think: bool | None = None  # None = not sent (e.g. a model without a thinking mode)


class Completion(BaseModel):
    """What a model returned for one call."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str
    thinking: str | None = None
    truncated: bool = False  # stopped by max_tokens rather than by the model
    prompt_tokens: int | None = None
    output_tokens: int | None = None


History = Sequence[tuple[str, str]]  # earlier turns: (user message, assistant reply)


class Model(ABC):
    """A chat model that answers one prompt in a fresh conversation, or after earlier turns of the same one.

    ``history`` holds the earlier turns as (user message, assistant reply) pairs; it is empty for one-turn tasks.
    """

    adapter: ClassVar[str]
    tag: str  # e.g. "llama3.1:8b"
    digest: str | None  # identifies the exact weights; None only if the API cannot report it

    @abstractmethod
    def generate(self, prompt: str, params: GenerationParams, history: History = ()) -> Completion:
        """Return the model's reply. Raises ModelError."""


def _messages(prompt: str, history: History = ()) -> list[dict[str, str]]:
    earlier = [
        message
        for user, assistant in history
        for message in ({"role": "user", "content": user}, {"role": "assistant", "content": assistant})
    ]
    return [*earlier, {"role": "user", "content": prompt}]


def transcript(prompt: str, history: History = ()) -> str:
    """A whole conversation as one text, for FakeModel scripts: "user: ...", "assistant: ..." blocks."""
    return "\n\n".join(f"{m['role']}: {m['content']}" for m in _messages(prompt, history))


def _post(client: httpx.Client, path: str, body: dict[str, Any]) -> dict[str, Any]:
    try:
        response = client.post(path, json=body)
    except httpx.TransportError as error:  # connection refused, timeout, ...
        raise ModelError(f"request to {client.base_url} failed: {error}", transient=True) from error
    if response.status_code >= 400:
        raise ModelError(
            f"{client.base_url} answered {response.status_code}: {response.text[:500]}",
            transient=response.status_code >= 500,
        )
    return response.json()


class OllamaModel(Model):
    """A model served by Ollama's native API (default: the local server)."""

    adapter = "ollama"

    def __init__(
        self,
        tag: str,
        *,
        base_url: str = "http://localhost:11434",
        timeout: float = 600.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.tag = tag
        self._client = client or httpx.Client(base_url=base_url, timeout=timeout)
        self.digest = self._lookup_digest()

    def _lookup_digest(self) -> str:
        try:
            response = self._client.get("/api/tags")
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise ModelError(f"cannot reach Ollama at {self._client.base_url}; is it running? ({error})") from error
        wanted = {self.tag, f"{self.tag}:latest"}
        for entry in response.json().get("models", []):
            if entry.get("name") in wanted or entry.get("model") in wanted:
                return entry["digest"]
        raise ModelError(f"model {self.tag!r} is not installed in Ollama; run: ollama pull {self.tag}")

    def generate(self, prompt: str, params: GenerationParams, history: History = ()) -> Completion:
        options: dict[str, Any] = {"temperature": params.temperature, "seed": params.seed}
        if params.top_k is not None:
            options["top_k"] = params.top_k
        if params.top_p is not None:
            options["top_p"] = params.top_p
        if params.max_tokens is not None:
            options["num_predict"] = params.max_tokens
        body: dict[str, Any] = {
            "model": self.tag,
            "messages": _messages(prompt, history),
            "stream": False,
            "options": options,
        }
        if params.think is not None:
            body["think"] = params.think
        data = _post(self._client, "/api/chat", body)
        message = data.get("message") or {}
        return Completion(
            text=message.get("content", ""),
            thinking=message.get("thinking") or None,
            truncated=data.get("done_reason") == "length",
            prompt_tokens=data.get("prompt_eval_count"),
            output_tokens=data.get("eval_count"),
        )


class OpenAICompatibleModel(Model):
    """A model behind an OpenAI-compatible ``/chat/completions`` API (e.g. Ollama's ``/v1`` or a hosted service).

    These APIs don't report a weights digest, so ``digest`` is None. The key is read from the environment variable
    named by ``api_key_env`` and is never stored or logged.
    """

    adapter = "openai"

    def __init__(
        self,
        tag: str,
        *,
        base_url: str,
        api_key_env: str | None = None,
        timeout: float = 600.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.tag = tag
        self.digest = None
        headers = {}
        if api_key_env:
            key = os.environ.get(api_key_env)
            if not key:
                raise ModelError(f"environment variable {api_key_env} is not set")
            headers["Authorization"] = f"Bearer {key}"
        self._client = client or httpx.Client(base_url=base_url, timeout=timeout, headers=headers)

    def generate(self, prompt: str, params: GenerationParams, history: History = ()) -> Completion:
        if params.think is not None:
            raise ModelError("the OpenAI-compatible adapter has no thinking switch; leave `think` out")
        if params.top_k not in (None, 0):
            raise ModelError("OpenAI-compatible APIs have no top_k; use top_k: 0 (off) or leave it out")
        body: dict[str, Any] = {
            "model": self.tag,
            "messages": _messages(prompt, history),
            "temperature": params.temperature,
            "seed": params.seed,
        }
        if params.top_p is not None:
            body["top_p"] = params.top_p
        if params.max_tokens is not None:
            body["max_tokens"] = params.max_tokens
        data = _post(self._client, "/chat/completions", body)
        choice = (data.get("choices") or [{}])[0]
        usage = data.get("usage") or {}
        return Completion(
            text=(choice.get("message") or {}).get("content") or "",
            truncated=choice.get("finish_reason") == "length",
            prompt_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
        )


@dataclass(frozen=True)
class FakeCall:
    prompt: str
    params: GenerationParams
    history: tuple[tuple[str, str], ...] = ()


Script = str | Sequence[str | Completion] | Callable[[str], str | Completion]


class FakeModel(Model):
    """A deterministic stand-in for tests. It never touches the network.

    ``script`` decides the replies:
    - a string: always that reply;
    - a list: one reply per call, in order (an error when they run out);
    - a function of the prompt: whatever it returns. In a later turn of a conversation it gets the whole
      conversation instead (see ``transcript``), so a script can react to the earlier turns.
    A reply may be a plain string or a full Completion (e.g. to test truncation).
    """

    adapter = "fake"

    def __init__(self, script: Script, *, tag: str = "fake", digest: str | None = "fake") -> None:
        self.script = script
        self.tag = tag
        self.digest = digest
        self.calls: list[FakeCall] = []

    def generate(self, prompt: str, params: GenerationParams, history: History = ()) -> Completion:
        self.calls.append(FakeCall(prompt=prompt, params=params, history=tuple(history)))
        if isinstance(self.script, str):
            reply: str | Completion = self.script
        elif callable(self.script):
            reply = self.script(transcript(prompt, history) if history else prompt)
        else:
            position = len(self.calls) - 1
            if position >= len(self.script):
                raise IndexError(f"FakeModel script has {len(self.script)} replies, but call {position + 1} was made")
            reply = self.script[position]
        return reply if isinstance(reply, Completion) else Completion(text=reply)
