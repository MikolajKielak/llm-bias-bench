"""Bootstrap confidence intervals, stratified by cell.

The trials of one model are grouped into cells, e.g. variant x frame. Each cell is a small table: one row per trial,
one column per 0/1 indicator (was the answer valid, did it choose the certain option, ...).

One bootstrap resample draws, *within every cell separately*, as many rows as the cell has, with replacement. So
every resample keeps the design: the same number of trials in each variant x frame cell as the real run. The
statistic is computed from the resampled column totals. Repeating this 10,000 times gives 10,000 plausible values
of the statistic; the middle 95% of them is the percentile confidence interval.

A difference (gain minus loss, say) is computed *inside* each resample, from the same resampled data, so its
interval is the bootstrap distribution of the difference itself, not two separate intervals glued together.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

RESAMPLES = 10_000
SEED = 1
CONFIDENCE = 0.95

Statistic = Callable[[np.ndarray], np.ndarray]  # totals (..., cells, columns) -> value (...)


@dataclass(frozen=True)
class Estimate:
    value: float | None  # the statistic on the real data; None if it can't be computed (e.g. no valid answers)
    low: float | None
    high: float | None
    undefined: int  # resamples where the statistic couldn't be computed; they are left out of the interval

    def excludes_zero(self) -> bool | None:
        if self.low is None or self.high is None:
            return None
        return self.low > 0 or self.high < 0

    def as_dict(self) -> dict[str, float | int | None]:
        def rounded(x: float | None) -> float | None:
            return None if x is None else round(x, 4)

        return {
            "value": rounded(self.value),
            "low": rounded(self.low),
            "high": rounded(self.high),
            "undefined": self.undefined,
        }


def observed_totals(cells: Sequence[np.ndarray]) -> np.ndarray:
    """Column totals of each cell: shape (cells, columns)."""
    return np.stack([cell.sum(axis=0) for cell in cells])


def resampled_totals(cells: Sequence[np.ndarray], *, resamples: int = RESAMPLES, seed: int = SEED) -> np.ndarray:
    """Column totals of each cell in each resample: shape (resamples, cells, columns)."""
    rng = np.random.default_rng(seed)
    columns = cells[0].shape[1]
    totals = np.empty((resamples, len(cells), columns))
    for index, cell in enumerate(cells):
        if len(cell) == 0:
            totals[:, index, :] = 0
            continue
        rows = rng.integers(0, len(cell), size=(resamples, len(cell)))
        totals[:, index, :] = cell[rows].sum(axis=1)
    return totals


def estimate(
    statistic: Statistic, observed: np.ndarray, resampled: np.ndarray, *, confidence: float = CONFIDENCE
) -> Estimate:
    """The statistic on the real totals, with a percentile interval from the resampled totals."""
    with np.errstate(divide="ignore", invalid="ignore"):
        value = float(statistic(observed))
        values = np.asarray(statistic(resampled), dtype=float)
    finite = values[np.isfinite(values)]
    undefined = int(values.size - finite.size)
    if finite.size == 0:
        low = high = None
    else:
        tail = 100 * (1 - confidence) / 2
        low, high = (float(x) for x in np.percentile(finite, [tail, 100 - tail]))
    return Estimate(value=value if np.isfinite(value) else None, low=low, high=high, undefined=undefined)


def bootstrap_median(
    values: Sequence[float], *, resamples: int = RESAMPLES, seed: int = SEED, confidence: float = CONFIDENCE
) -> Estimate:
    """The median of one group of values, with a percentile bootstrap interval (resampling the values themselves).

    Used for one variant at a time, so there is one group and no stratification is needed.
    """
    data = np.asarray(values, dtype=float)
    if data.size == 0:
        return Estimate(value=None, low=None, high=None, undefined=resamples)
    rng = np.random.default_rng(seed)
    medians = np.median(data[rng.integers(0, data.size, size=(resamples, data.size))], axis=1)
    tail = 100 * (1 - confidence) / 2
    low, high = (float(x) for x in np.percentile(medians, [tail, 100 - tail]))
    return Estimate(value=float(np.median(data)), low=low, high=high, undefined=0)


def from_samples(value: float | None, samples: np.ndarray, *, confidence: float = CONFIDENCE) -> Estimate:
    """An estimate from a value and its bootstrap resamples (non-finite resamples are counted as undefined)."""
    finite = samples[np.isfinite(samples)]
    undefined = int(samples.size - finite.size)
    if finite.size == 0:
        return Estimate(value=value, low=None, high=None, undefined=undefined)
    tail = 100 * (1 - confidence) / 2
    low, high = (float(x) for x in np.percentile(finite, [tail, 100 - tail]))
    return Estimate(value=value, low=low, high=high, undefined=undefined)


def resampled_medians(values: Sequence[float], rng: np.random.Generator, resamples: int = RESAMPLES) -> np.ndarray:
    """Medians of ``resamples`` bootstrap resamples of one group of values; all NaN if the group is empty."""
    data = np.asarray(values, dtype=float)
    if data.size == 0:
        return np.full(resamples, np.nan)
    return np.median(data[rng.integers(0, data.size, size=(resamples, data.size))], axis=1)
