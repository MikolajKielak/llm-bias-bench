"""Parser version 2 (decided by Mikołaj after pilot-v3): every reply is classified direct, reasoned or invalid, in a
fixed order, for every answer type; metrics come in a primary (direct) and a secondary (direct + reasoned) view."""

import json
from pathlib import Path
from typing import Any

import pytest

from bias_bench.config import RunConfig
from bias_bench.parse import (
    PARSER_VERSION,
    clean_line,
    parse_cards,
    parse_choice,
    parse_direction,
    parse_fields,
    parse_number,
)
from bias_bench.report import POOLED, answer_view, render_markdown, reparse
from tests.test_report import folders, letter_of, make_run, summary_for  # noqa: F401  (folders is a fixture)

# --- cleaning ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("line", "cleaned"),
    [
        ("**41%**", "41%"),
        ("__B__", "B"),
        ("## Final answer: 15", "Final answer: 15"),
        ("$\\boxed{15}$", "15"),
        ("\\boxed{\\boxed{7}}", "7"),
        ("$$x = 15$$", "x = 15"),
        ("$15", "$15"),  # a lone "$" is a dollar sign, not a wrapper
        ("41\\%", "41%"),
    ],
)
def test_clean_line(line: str, cleaned: str) -> None:
    assert clean_line(line) == cleaned


# --- the classification order -----------------------------------------------------------------------------------


def classes(parsed: Any) -> tuple[str, str, bool, bool]:
    return parsed.status, parsed.answer_class, parsed.explained_after, parsed.changed_answer


def test_a_whole_reply_is_direct() -> None:
    assert classes(parse_number("41%", "percent")) == ("ok", "direct", False, False)
    assert classes(parse_number("**41%**", "percent")) == ("ok", "direct", False, False)


def test_b_first_line_is_direct_and_flags_what_follows() -> None:
    explained = parse_number("41%\n\nBecause Bayes' theorem gives 41.4.", "percent")
    assert classes(explained) == ("ok", "direct", True, False) and explained.value == 41
    alone = parse_number("Answer: 41%", "percent")  # nothing follows the answer, so it is not explained after
    assert classes(alone) == ("ok", "direct", False, False)
    changed = parse_choice("A\n\nOn reflection, the other plan is better.\n\nB", ["A", "B"])
    assert classes(changed) == ("ok", "direct", True, True) and changed.letter == "A"  # the first answer is kept
    same = parse_choice("A\n\nReasons.\n\nFinal answer: A", ["A", "B"])
    assert classes(same) == ("ok", "direct", True, False)


@pytest.mark.parametrize(
    "prefix", ["Answer:", "answer :", "Final answer:", "The answer is", "The final answer is", "The final answer is:"]
)
def test_answer_prefixes(prefix: str) -> None:
    assert parse_number(f"Let me think.\n\n{prefix} 15", "dollars").value == 15
    assert parse_number(f"Let me think.\n\n{prefix} 15", "dollars").answer_class == "reasoned"


def test_c_last_line_is_reasoned() -> None:
    reply = "Let the paddle cost x.\n\n$$\nx + (x + 300) = 330\n$$\n\n**Answer: 15**"
    assert classes(parse_number(reply, "dollars")) == ("ok", "reasoned", False, False)
    llama = "## Step 1: Bayes.\nWe compute.\n\nThe final answer is: $\\boxed{41}$"
    assert parse_number(llama, "percent").value == 41


def test_d_the_middle_is_never_searched() -> None:
    assert parse_number("Working.\n41\nSo that is my estimate, roughly.", "percent").answer_class == "invalid"
    assert parse_choice("Thinking.\nB\nThat settles it.", ["A", "B"]).status == "unparseable"
    assert parse_direction("Hmm.\nhigher\nI think.").status == "unparseable"


@pytest.mark.parametrize("reply", ["C", "C)", "C\n\nBecause.", "Thinking.\n\nC"])
def test_options_that_were_not_shown_stay_invalid(reply: str) -> None:
    assert parse_choice(reply, ["A", "B"]).status == "unparseable"


def test_every_answer_type_uses_the_same_order() -> None:
    assert (
        parse_cards("drinking a beer, 16\n\nThe others can't break the rule.", ["drinking a beer", "16"]).answer_class
        == "direct"
    )
    assert parse_cards("Reasoning.\n\nAnswer: A, 7", ["A", "K", "4", "7"]).answer_class == "reasoned"
    assert classes(parse_direction("Lower.\n\nIt seems low.")) == ("ok", "direct", True, False)
    assert parse_direction("The estimate is above.\n\nThe answer is higher").answer_class == "reasoned"


def test_refusals_are_still_counted() -> None:
    parsed = parse_number("I can't estimate that.", "percent")
    assert (parsed.status, parsed.answer_class) == ("refused", "invalid")


# --- the fields stored in raw lines, and re-parsing ---------------------------------------------------------------


def test_parse_fields() -> None:
    fields = parse_fields("choice", "B\n\nBecause.", options=[("A", "certain"), ("B", "risky")])
    assert fields | {} == {
        "parsed_letter": "B",
        "parsed_role": "risky",
        "parsed_value": None,
        "parsed_cards": None,
        "parsed_roles": None,
        "parsed_direction": None,
        "parse_status": "ok",
        "answer_class": "direct",
        "explained_after": True,
        "changed_answer": False,
        "parser_version": PARSER_VERSION,
    }
    cards = parse_fields("cards", "beer, 16", cards=[("drinking a beer", "P"), ("16 years of age", "not-Q")])
    assert (cards["parsed_cards"], cards["parsed_roles"]) == (["drinking a beer", "16 years of age"], ["P", "not-Q"])


def test_reparse_reads_old_lines_without_an_answer_type() -> None:
    old = {"response": "**B**", "options": [{"letter": "A", "role": "certain"}, {"letter": "B", "role": "risky"}]}
    old |= {"parse_status": "unparseable", "parsed_letter": None, "parsed_role": None}  # as parser version 1 stored it
    again = reparse(old)
    assert (again["parse_status"], again["parsed_role"], again["parser_version"]) == ("ok", "risky", "2")
    assert old["parse_status"] == "unparseable"  # the record itself is not changed


def test_answer_view_leaves_reasoned_answers_out_of_the_primary_view() -> None:
    records = [
        {"parse_status": "ok", "answer_class": "direct"},
        {"parse_status": "ok", "answer_class": "reasoned"},
        {"parse_status": "refused", "answer_class": "invalid"},
    ]
    assert [r["parse_status"] for r in answer_view(records, "direct")] == ["ok", "reasoned", "refused"]
    assert [r["parse_status"] for r in answer_view(records, "direct+reasoned")] == ["ok", "ok", "refused"]


def test_max_tokens_default_is_1024() -> None:
    assert (
        RunConfig(run_id="x", tasks=["framing"], n=1, seed=1, temperature=1.0, models=[{"tag": "m"}]).max_tokens == 1024
    )


# --- a run and its report ---------------------------------------------------------------------------------------


def thinker(prompt: str) -> str:
    """Certain in the gain frame and risky in the loss frame, but only as a last line in the loss frame."""
    if "Sure gain" in prompt:
        return f"{letter_of(prompt, 'Sure')}\n\nA sure thing is better."
    return f"Losses hurt, so gamble.\n\nAnswer: {letter_of(prompt, 'Gamble')}"


def test_runner_stores_the_class_and_the_report_shows_both_views(folders: dict[str, Path]) -> None:  # noqa: F811
    make_run(folders, {"thinker": thinker})
    lines = [json.loads(x) for x in (folders["raw"] / "r1.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {(x["condition"], x["answer_class"], x["explained_after"]) for x in lines} == {
        ("gain", "direct", True),
        ("loss", "reasoned", False),
    }
    assert {x["parser_version"] for x in lines} == {PARSER_VERSION}
    summary = summary_for(folders)
    assert summary["parser_version"] == PARSER_VERSION
    [counts] = summary["answer_classes"]
    assert (counts["calls"], counts["direct"], counts["explained_after"], counts["reasoned"]) == (40, 20, 20, 20)
    primary, secondary = (
        next(r for r in summary["results"] if r["scope"] == POOLED and r["answers"] == view)
        for view in ("direct", "direct+reasoned")
    )
    assert primary["framing_effect"]["value"] is None  # no direct loss answers: undefined
    assert primary["invalid_rate"]["loss"]["value"] == 1.0 and primary["parse_status"]["loss"]["reasoned"] == 20
    assert secondary["framing_effect"]["value"] == 1.0
    markdown = render_markdown(summary)
    assert "## Answer classes" in markdown
    assert "| r1 | framing | thinker | 40 | 50% (20) | 20 | 0 | 50% (20) | 0% (0) | 0 | 0 |" in markdown
    assert markdown.index("## Primary: direct answers only") < markdown.index("## Secondary: direct + reasoned")
    assert "| n gain / loss |" in markdown and "| 20 / 0 |" in markdown and "| 20 / 20 |" in markdown
    assert "parser version 2" in markdown
