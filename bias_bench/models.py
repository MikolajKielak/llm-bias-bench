"""Model adapters. Every adapter has the same interface, so the runner doesn't care which model it talks to."""

from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
from dataclasses import dataclass


class Model(ABC):
    """A chat model that answers one prompt in a fresh conversation, with no system prompt."""

    tag: str  # e.g. "llama3.2:3b"
    digest: str  # identifies the exact weights, recorded with every call

    @abstractmethod
    def generate(self, prompt: str, *, temperature: float, seed: int) -> str:
        """Return the model's raw reply text."""


@dataclass(frozen=True)
class FakeCall:
    prompt: str
    temperature: float
    seed: int


class FakeModel(Model):
    """A deterministic stand-in for tests. It never touches the network.

    ``script`` decides the replies:
    - a string: always that reply;
    - a list of strings: one per call, in order (an error when they run out);
    - a function of the prompt: whatever it returns.
    """

    def __init__(
        self, script: str | Sequence[str] | Callable[[str], str], *, tag: str = "fake", digest: str = "fake"
    ) -> None:
        self.script = script
        self.tag = tag
        self.digest = digest
        self.calls: list[FakeCall] = []

    def generate(self, prompt: str, *, temperature: float, seed: int) -> str:
        self.calls.append(FakeCall(prompt=prompt, temperature=temperature, seed=seed))
        if isinstance(self.script, str):
            return self.script
        if callable(self.script):
            return self.script(prompt)
        position = len(self.calls) - 1
        if position >= len(self.script):
            raise IndexError(f"FakeModel script has {len(self.script)} replies, but call {position + 1} was made")
        return self.script[position]
