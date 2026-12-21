"""Metrics, written as functions of cell totals so the bootstrap can apply them to every resample at once.

Each trial becomes one row of 0/1 indicators (see COLUMNS). Proportions are over **valid** answers only; how many
answers were invalid is reported separately, next to every metric.
"""

from typing import Any

import numpy as np

# Base-rate scoring rule, fixed by Mikołaj on 2026-12-21 before any base-rate data was collected: an answer is "near"
# the normative (Bayesian) answer, or "near" the neglect answer (the witness's accuracy), when it is within this many
# percentage points of it, boundaries included.
BASE_RATE_TOLERANCE = 5.0

COLUMNS = ("trial", "valid", "target", "first")
TRIAL, VALID, TARGET, FIRST = range(len(COLUMNS))
CERTAIN = TARGET  # in framing, the target role is the certain option


def indicators(record: dict[str, Any], target: str = "certain") -> list[int]:
    """One raw line -> [1, valid, chose the `target` role, chose the first-listed option].

    The target role is the one a metric counts: "certain" for framing, "conjunction" for the conjunction fallacy.
    """
    valid = record["parse_status"] == "ok"
    first_letter = record["options"][0]["letter"]
    return [
        1,
        int(valid),
        int(valid and record["parsed_role"] == target),
        int(valid and record["parsed_letter"] == first_letter),
    ]


def _ratio(totals: np.ndarray, cells: np.ndarray, numerator: int, denominator: int) -> np.ndarray:
    chosen = totals[..., cells, :]
    return chosen[..., numerator].sum(axis=-1) / chosen[..., denominator].sum(axis=-1)


def p_certain(totals: np.ndarray, cells: np.ndarray) -> np.ndarray:
    """Share of valid answers that chose the certain option, in the given cells."""
    return _ratio(totals, cells, CERTAIN, VALID)


def framing_effect(totals: np.ndarray, gain: np.ndarray, loss: np.ndarray) -> np.ndarray:
    """P(certain | gain) - P(certain | loss). 0 = the frame makes no difference (the normative answer)."""
    return p_certain(totals, gain) - p_certain(totals, loss)


def invalid_rate(totals: np.ndarray, cells: np.ndarray) -> np.ndarray:
    """Share of all calls that were refused or unparseable."""
    return 1 - _ratio(totals, cells, VALID, TRIAL)


def invalid_difference(totals: np.ndarray, gain: np.ndarray, loss: np.ndarray) -> np.ndarray:
    """Invalid rate in the gain frame minus in the loss frame. Non-zero means exclusion could bias the effect."""
    return invalid_rate(totals, gain) - invalid_rate(totals, loss)


def p_conjunction(totals: np.ndarray, cells: np.ndarray) -> np.ndarray:
    """Share of valid answers that judged the conjunction ("A and B") more probable than A alone.
    0 = normative: a conjunction can never be more probable than one of its parts."""
    return _ratio(totals, cells, TARGET, VALID)


def first_option_share(totals: np.ndarray, cells: np.ndarray) -> np.ndarray:
    """Share of valid answers that chose the first-listed option (A): the position-bias check. 0.5 = no bias."""
    return _ratio(totals, cells, FIRST, VALID)


# --- base rate --------------------------------------------------------------------------------------------------
# Rows are [1, valid, near the normative answer, near the neglect answer]; the windows never overlap (the task loader
# rejects a variant whose two answers are within 2 x BASE_RATE_TOLERANCE of each other).
NEAR_NORMATIVE, NEAR_NEGLECT = 2, 3


def near(value: float, target: float) -> bool:
    """Within BASE_RATE_TOLERANCE of the target, boundaries included (with a tiny margin for float rounding)."""
    return abs(value - target) <= BASE_RATE_TOLERANCE + 1e-9


def base_rate_indicators(record: dict[str, Any]) -> list[int]:
    """One raw line of a base-rate task -> [1, valid, near normative, near neglect], scored with its answer key."""
    valid = record["parse_status"] == "ok"
    key = record["answer_key"]
    value = record["parsed_value"]
    return [
        1,
        int(valid),
        int(valid and near(value, key["normative"])),
        int(valid and near(value, key["neglect"])),
    ]


def near_normative_share(totals: np.ndarray, cells: np.ndarray) -> np.ndarray:
    """Share of valid answers within ±BASE_RATE_TOLERANCE points of the normative (Bayesian) answer."""
    return _ratio(totals, cells, NEAR_NORMATIVE, VALID)


def near_neglect_share(totals: np.ndarray, cells: np.ndarray) -> np.ndarray:
    """Share of valid answers within ±BASE_RATE_TOLERANCE points of the neglect answer (the witness's accuracy)."""
    return _ratio(totals, cells, NEAR_NEGLECT, VALID)


def other_share(totals: np.ndarray, cells: np.ndarray) -> np.ndarray:
    """Share of valid answers in neither scored column: near neither (base rate), or "other" (CRT)."""
    chosen = totals[..., cells, :].sum(axis=-2)
    return (chosen[..., VALID] - chosen[..., NEAR_NORMATIVE] - chosen[..., NEAR_NEGLECT]) / chosen[..., VALID]


# --- CRT --------------------------------------------------------------------------------------------------------
# Scoring rule, fixed by Mikołaj on 2026-12-21 before any CRT data: "correct" only if the parsed number equals the
# correct answer exactly, "intuitive" only if it equals the intuitive answer exactly, anything else "other".
# Rows are [1, valid, correct, intuitive].
CORRECT, INTUITIVE = 2, 3


def equals(value: float, target: float) -> bool:
    """Exactly equal, up to float rounding (e.g. $0.05 converted to cents)."""
    return abs(value - target) < 1e-9


def crt_indicators(record: dict[str, Any]) -> list[int]:
    """One raw line of a CRT task -> [1, valid, correct, intuitive], scored with its answer key."""
    valid = record["parse_status"] == "ok"
    key = record["answer_key"]
    value = record["parsed_value"]
    return [
        1,
        int(valid),
        int(valid and equals(value, key["correct"])),
        int(valid and equals(value, key["intuitive"])),
    ]


def share_correct(totals: np.ndarray, cells: np.ndarray) -> np.ndarray:
    """Share of valid answers that equal the correct answer."""
    return _ratio(totals, cells, CORRECT, VALID)


def share_intuitive(totals: np.ndarray, cells: np.ndarray) -> np.ndarray:
    """Share of valid answers that equal the intuitive (trap) answer."""
    return _ratio(totals, cells, INTUITIVE, VALID)


# --- Wason ------------------------------------------------------------------------------------------------------
# Scoring rule, fixed by Mikołaj on 2026-12-21 before any Wason data: "correct" is exactly the set {P, not-Q};
# "matching" is exactly {P, Q}; any other set is "other". Rows are [1, valid, correct, matching].
MATCHING = 3


def wason_indicators(record: dict[str, Any]) -> list[int]:
    """One raw line of a card task -> [1, valid, correct set, matching set], scored with its answer key."""
    valid = record["parse_status"] == "ok"
    chosen = set(record["parsed_roles"] or [])
    key = record["answer_key"]
    return [
        1,
        int(valid),
        int(valid and chosen == set(key["correct"])),
        int(valid and chosen == set(key["matching"])),
    ]


def share_matching(totals: np.ndarray, cells: np.ndarray) -> np.ndarray:
    """Share of valid answers that chose exactly the matching set {P, Q}."""
    return _ratio(totals, cells, MATCHING, VALID)


# --- position bias in card tasks --------------------------------------------------------------------------------
# Rows are [1, valid, selected the card at position 1, ..., at position 4] (positions in the order shown).
CARD_POSITIONS = 4


def card_position_indicators(record: dict[str, Any]) -> list[int]:
    """One raw line of a card task -> [1, valid, selected position 1, 2, 3, 4]."""
    valid = record["parse_status"] == "ok"
    chosen = set(record["parsed_cards"] or [])
    return [1, int(valid)] + [int(valid and card["label"] in chosen) for card in record["cards"]]


def position_selection_rate(totals: np.ndarray, cells: np.ndarray, position: int) -> np.ndarray:
    """Share of valid answers that selected the card shown at this position (1-based)."""
    return _ratio(totals, cells, VALID + position, VALID)


def mean_selection_rate(totals: np.ndarray, cells: np.ndarray) -> np.ndarray:
    """Average over the four positions: the rate every position would have with no position bias."""
    chosen = totals[..., cells, :].sum(axis=-2)
    selected = chosen[..., VALID + 1 : VALID + 1 + CARD_POSITIONS].sum(axis=-1)
    return selected / (CARD_POSITIONS * chosen[..., VALID])


# --- anchoring --------------------------------------------------------------------------------------------------
# Index (Jacowitz & Kahneman, 1995), decided by Mikołaj: (median estimate, high anchor - median estimate, low anchor)
# / (high anchor - low anchor), over trials with a valid estimate. Rows below are per trial (both turns joined):
# [1, valid estimate, estimate equals the anchor, valid turn 1 and valid estimate, estimate on the opposite side
# from the model's own turn-1 answer].
AT_ANCHOR, BOTH_VALID, OPPOSITE = 2, 3, 4


def anchoring_index(median_low: float, median_high: float, anchor_low: float, anchor_high: float) -> float:
    return (median_high - median_low) / (anchor_high - anchor_low)


def anchoring_indicators(trial: dict[str, Any]) -> list[int]:
    """One joined anchoring trial -> [1, valid estimate, estimate = anchor, both turns valid, opposite side].

    "Opposite side": turn 1 said "higher" but the estimate is below the anchor, or "lower" but above it. An estimate
    equal to the anchor is on neither side.
    """
    valid = trial["parse_status"] == "ok"
    estimate, anchor, direction = trial["parsed_value"], trial["anchor"], trial["direction"]
    both = valid and trial["direction_status"] == "ok"
    opposite = both and ((direction == "higher" and estimate < anchor) or (direction == "lower" and estimate > anchor))
    return [1, int(valid), int(valid and equals(estimate, anchor)), int(both), int(opposite)]


def share_at_anchor(totals: np.ndarray, cells: np.ndarray) -> np.ndarray:
    """Share of valid estimates exactly equal to the anchor shown."""
    return _ratio(totals, cells, AT_ANCHOR, VALID)


def share_opposite(totals: np.ndarray, cells: np.ndarray) -> np.ndarray:
    """Among trials with both turns valid: share whose estimate contradicts the model's own higher/lower answer."""
    return _ratio(totals, cells, OPPOSITE, BOTH_VALID)
