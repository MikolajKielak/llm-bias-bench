"""Metrics, written as functions of cell totals so the bootstrap can apply them to every resample at once.

Each trial becomes one row of 0/1 indicators (see COLUMNS). Proportions are over **valid** answers only; how many
answers were invalid is reported separately, next to every metric.
"""

from typing import Any

import numpy as np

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
