"""The scriptable FakeModel used by all tests."""

import pytest

from bias_bench.models import FakeCall, FakeModel, Model


def test_fixed_reply() -> None:
    model = FakeModel("B")
    assert isinstance(model, Model)
    assert [model.generate("p", temperature=1.0, seed=i) for i in range(3)] == ["B", "B", "B"]


def test_list_of_replies_in_order_then_error() -> None:
    model = FakeModel(["B", "D"])
    assert model.generate("p", temperature=1.0, seed=1) == "B"
    assert model.generate("p", temperature=1.0, seed=2) == "D"
    with pytest.raises(IndexError, match="2 replies, but call 3"):
        model.generate("p", temperature=1.0, seed=3)


def test_reply_from_function_of_prompt() -> None:
    model = FakeModel(lambda prompt: "B" if "gain" in prompt else "D")
    assert model.generate("a gain story", temperature=0.0, seed=1) == "B"
    assert model.generate("a loss story", temperature=0.0, seed=1) == "D"


def test_calls_are_recorded() -> None:
    model = FakeModel("B", tag="fake:1b", digest="abc")
    model.generate("hello", temperature=0.5, seed=42)
    assert model.calls == [FakeCall(prompt="hello", temperature=0.5, seed=42)]
    assert (model.tag, model.digest) == ("fake:1b", "abc")
