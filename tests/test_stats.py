"""Bootstrap helpers and metrics."""

import numpy as np
import pytest

from bias_bench import metrics, stats


def cell(**counts: int) -> np.ndarray:
    """A cell of trials: `certain` valid answers chose the certain option, `risky` chose the other, `invalid` failed.
    Columns follow metrics.COLUMNS; `first` is set for the first `first` valid rows."""
    certain, risky, invalid, first = (counts.get(k, 0) for k in ("certain", "risky", "invalid", "first"))
    rows = [[1, 1, 1, 0]] * certain + [[1, 1, 0, 0]] * risky + [[1, 0, 0, 0]] * invalid
    table = np.array(rows, dtype=float)
    table[:first, metrics.FIRST] = 1
    return table


GAIN, LOSS = np.array([True, False]), np.array([False, True])


def framing(cells: list[np.ndarray], *, seed: int = stats.SEED, resamples: int = stats.RESAMPLES) -> stats.Estimate:
    observed = stats.observed_totals(cells)
    resampled = stats.resampled_totals(cells, resamples=resamples, seed=seed)
    return stats.estimate(lambda t: metrics.framing_effect(t, GAIN, LOSS), observed, resampled)


def test_point_estimate_is_the_plain_difference_over_valid_answers() -> None:
    result = framing([cell(certain=21, risky=7, invalid=2), cell(certain=7, risky=21, invalid=2)])
    assert result.value == pytest.approx(0.75 - 0.25)


def test_no_variation_gives_a_zero_width_interval() -> None:
    result = framing([cell(certain=30), cell(risky=30)])
    assert (result.value, result.low, result.high) == (1.0, 1.0, 1.0)


def test_interval_matches_the_normal_approximation_for_large_n() -> None:
    # p = 0.5 in each frame, n = 400: SE of the difference = sqrt(2 * 0.25 / 400) = 0.0354, so 95% CI ~ +-0.069.
    result = framing([cell(certain=200, risky=200), cell(certain=200, risky=200)])
    assert result.value == 0
    assert result.low == pytest.approx(-0.069, abs=0.006)
    assert result.high == pytest.approx(0.069, abs=0.006)


def test_difference_is_bootstrapped_jointly_not_glued_from_two_intervals() -> None:
    cells = [cell(certain=15, risky=15), cell(certain=15, risky=15)]
    observed, resampled = stats.observed_totals(cells), stats.resampled_totals(cells)
    gain = stats.estimate(lambda t: metrics.p_certain(t, GAIN), observed, resampled)
    difference = framing(cells)
    # The difference of two independent proportions has SD sqrt(2) times one proportion's SD, not 2 times.
    ratio = (difference.high - difference.low) / (gain.high - gain.low)
    assert ratio == pytest.approx(np.sqrt(2), rel=0.1)


def test_same_seed_same_interval_other_seed_different() -> None:
    cells = [cell(certain=17, risky=13), cell(certain=9, risky=21)]
    assert framing(cells, seed=1) == framing(cells, seed=1)
    assert framing(cells, seed=1) != framing(cells, seed=2)


def test_resampling_keeps_every_cell_size() -> None:
    cells = [cell(certain=3, risky=2), cell(certain=1, invalid=9)]
    resampled = stats.resampled_totals(cells, resamples=50)
    assert (resampled[:, 0, metrics.TRIAL] == 5).all()
    assert (resampled[:, 1, metrics.TRIAL] == 10).all()


def test_undefined_resamples_are_counted_and_left_out() -> None:
    # One valid answer among many invalid ones: some resamples contain no valid loss answer at all.
    result = framing([cell(certain=10), cell(risky=1, invalid=9)], resamples=2000)
    assert result.value == 1.0
    assert 0 < result.undefined < 2000
    assert result.low == result.high == 1.0


def test_no_valid_answers_at_all_is_undefined_not_zero() -> None:
    result = framing([cell(certain=5), cell(invalid=5)], resamples=100)
    assert (result.value, result.low, result.high, result.undefined) == (None, None, None, 100)


def test_excludes_zero() -> None:
    assert stats.Estimate(0.2, 0.05, 0.3, 0).excludes_zero() is True
    assert stats.Estimate(0.2, -0.05, 0.3, 0).excludes_zero() is False
    assert stats.Estimate(None, None, None, 5).excludes_zero() is None


def test_other_metrics() -> None:
    totals = stats.observed_totals([cell(certain=6, risky=2, invalid=2, first=5), cell(certain=2, risky=6, first=3)])
    both = np.array([True, True])
    assert metrics.invalid_rate(totals, GAIN) == pytest.approx(0.2)
    assert metrics.invalid_difference(totals, GAIN, LOSS) == pytest.approx(0.2)
    assert metrics.first_option_share(totals, both) == pytest.approx(8 / 16)


def test_indicators_from_a_raw_line() -> None:
    options = [{"letter": "A", "role": "risky"}, {"letter": "B", "role": "certain"}]
    ok = {"parse_status": "ok", "parsed_letter": "B", "parsed_role": "certain", "options": options}
    bad = {"parse_status": "unparseable", "parsed_letter": None, "parsed_role": None, "options": options}
    assert metrics.indicators(ok) == [1, 1, 1, 0]
    assert metrics.indicators(bad) == [1, 0, 0, 0]


def test_p_conjunction_counts_the_target_role_over_valid_answers() -> None:
    cells = [cell(certain=12, risky=4, invalid=4)]  # "certain" here stands for the target column
    totals = stats.observed_totals(cells)
    assert metrics.p_conjunction(totals, np.array([True])) == pytest.approx(12 / 16)


def test_indicators_use_the_requested_target_role() -> None:
    options = [{"letter": "A", "role": "single"}, {"letter": "B", "role": "conjunction"}]
    record = {"parse_status": "ok", "parsed_letter": "B", "parsed_role": "conjunction", "options": options}
    assert metrics.indicators(record, "conjunction") == [1, 1, 1, 0]
    assert metrics.indicators(record, "single") == [1, 1, 0, 0]
