"""The sensitivity checks, on small hand-made records."""

from typing import Any

import pytest

from bias_bench.sensitivity import _anchoring_means, _option_order, _wason_bounds, closing_percentage, count_closing


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ("Working.\n\nSo, the probability is approximately 17.24%.", 17.24),
        ("The base rate is 15%. So the answer is **41%**.", 41.0),  # only the last sentence is read
        ("The answer is 41 percent.", 41.0),
        ("It is 41% or 80%.", None),  # two different percentages
        ("It is 41%, yes, 41%.", 41.0),
        ("The answer is 0.41.", None),  # no percent sign
        ("That gives 140%.", None),
        ("The probability is 41%.\nI hope this helps!", None),  # the middle of a reply is never searched
        ("", None),
    ],
)
def test_closing_percentage(reply: str, expected: float | None) -> None:
    assert closing_percentage(reply) == expected


def test_only_unparseable_replies_are_recovered() -> None:
    reply = {"response": "So it is 41%.", "answer_class": "invalid", "parsed_value": None}
    assert count_closing(reply | {"parse_status": "unparseable"})["parsed_value"] == 41.0
    refused = reply | {"parse_status": "refused"}
    assert count_closing(refused) is refused


def framing(condition: str, first: str, certain: int, risky: int) -> list[dict[str, Any]]:
    options = [{"letter": "A", "role": first}, {"letter": "B", "role": "risky" if first == "certain" else "certain"}]
    letters = {o["role"]: o["letter"] for o in options}
    return [
        {
            "variant": "i",
            "variant_kind": "isomorph",
            "condition": condition,
            "options": options,
            "parse_status": "ok",
            "parsed_role": role,
            "parsed_letter": letters[role],
        }
        for role in ["certain"] * certain + ["risky"] * risky
    ]


def test_opposite_effects_in_the_two_orders_are_kept_apart() -> None:
    records = framing("gain", "certain", 18, 2) + framing("loss", "certain", 4, 16)
    records += framing("gain", "risky", 4, 16) + framing("loss", "risky", 18, 2)
    (row,) = _option_order(records, resamples=500, seed=1)
    assert (row["certain_first"]["value"], row["risky_first"]["value"]) == (0.7, -0.7)
    assert row["difference"]["value"] == 1.4 and row["difference"]["low"] > 0


def test_wason_bounds_count_every_reply() -> None:
    def reply(status: str, roles: list[str] | None) -> dict[str, Any]:
        key = {"correct": ["P", "not-Q"], "matching": ["P", "Q"]}
        return {"variant": "v", "parse_status": status, "parsed_roles": roles, "answer_key": key}

    records = [reply("ok", ["P", "not-Q"])] * 5 + [reply("ok", ["P", "Q"])] * 3 + [reply("unparseable", None)] * 2
    (row,) = _wason_bounds(records)
    assert (row["correct"], row["if_all_wrong"], row["if_all_right"]) == (0.625, 0.5, 0.7)
    assert row["not_counted"] == 0.2


def anchoring(condition: str, values: list[float | None]) -> list[dict[str, Any]]:
    base = {"variant": "v", "condition": condition, "parsed_direction": "higher"}
    lines = []
    for i, value in enumerate(values):
        lines.append(base | {"trial_index": i, "turn": 1, "parse_status": "ok", "parsed_value": None})
        status = "unparseable" if value is None else "ok"
        lines.append(base | {"trial_index": i, "turn": 2, "parse_status": status, "parsed_value": value})
    return lines


def test_means_show_a_shift_that_the_median_hides() -> None:
    records = anchoring("low", [21, 21, 21, 21, 21]) + anchoring("high", [21, 21, 21, 41, 41])
    (row,) = _anchoring_means(records, model="m", resamples=500, seed=1)
    assert row["median"] == {"low": 21.0, "high": 21.0}
    assert row["mean"] == {"low": 21.0, "high": 29.0} and row["difference"]["value"] == 8.0


def test_an_anchor_without_valid_estimates_gives_no_difference() -> None:
    (row,) = _anchoring_means(anchoring("low", [21]) + anchoring("high", [None]), model="m", resamples=50, seed=1)
    assert row["mean"] is None and row["difference"]["value"] is None and row["not_counted"] == 0.5
