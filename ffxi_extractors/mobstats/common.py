"""What every mob stat method shares: the row it writes, the likelihood interval, and the filter that leaves
flagged captures out."""

from collections.abc import Callable, Iterable

from ffxi_extractors.extract import LENS

FLAGGED = "capture_id NOT IN (SELECT capture_id FROM capture_trust FINAL WHERE trust = 'flagged')"
EXACT, MODEL, RANGE, BOUND = "exact fit", "model fit", "statistical range", "bound"
# A log-likelihood drop of 1.92 from the best is a 95% interval for one parameter.
DROP = 1.92


def lens(capture_id: str, idx: int) -> str:
    return f"{LENS}{capture_id}#packet={idx}"


def row(zone_id: int, mob_name: str, level: int | None, stat: str, method: str, label: str, *,
        est: int | None = None, lo: int | None = None, hi: int | None = None, n: int, captures: int,
        bar: int, sufficient: bool, assumes: str, proofs: Iterable[str] = ()) -> dict:  # fmt: skip
    return {"zone_id": zone_id, "mob_name": mob_name, "level": level, "stat": stat, "method": method,
            "label": label, "est": est, "lo": lo, "hi": hi, "n": n, "captures": captures, "bar": bar,
            "sufficient": sufficient, "assumes": assumes, "proofs": sorted(set(proofs))[:3]}  # fmt: skip


def interval(grid: range, ll: Callable[[int], float]) -> tuple[int, int | None, int | None]:
    """The best value on the grid, and the least and greatest within DROP of it; a side that reaches the
    grid's edge is open (None): the samples cannot tell values past it apart."""
    scores = [(v, ll(v)) for v in grid]
    best = max(s for _, s in scores)
    top = [v for v, s in scores if s == best]
    near = [v for v, s in scores if best - s <= DROP]
    lo, hi = min(near), max(near)
    return top[len(top) // 2], (None if lo == grid[0] else lo), (None if hi == grid[-1] else hi)
