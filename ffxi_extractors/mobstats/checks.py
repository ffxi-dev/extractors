"""Evasion and defense from /check replies (check_results): each fresh reply bounds the mob at its level,
and the bounds intersect. Evasion is exact when they meet; defense is a bound only, its thresholds being
unconfirmed."""

from collections import defaultdict

from ffxi_extractors import store
from ffxi_extractors.mobstats.common import BOUND, EXACT, FLAGGED, lens, row

BAR = 2  # replies: one each side meets in a value
EVASION = ("BG Wiki Accuracy: low evasion when ACC >= EVA + 10, high when ACC < EVA - 30, read before level"
           " correction (FFO's wording reads one lower); main-hand accuracy from a /checkparam no gear or"
           " effect change followed")  # fmt: skip
DEFENSE = ("BG Wiki pDIF: high defense below ATT/DEF 1, low above 1.25, which neither wiki confirms; attack"
           " from a status update no gear or effect change followed")  # fmt: skip
SQL = f"""
SELECT zone_id, mob_name, level, capture_id, idx, evasion_lo, evasion_hi, defense_lo, defense_hi
FROM check_results
WHERE {FLAGGED} AND zone_id IS NOT NULL AND mob_name IS NOT NULL AND level IS NOT NULL
  AND (evasion_lo IS NOT NULL OR evasion_hi IS NOT NULL OR defense_lo IS NOT NULL OR defense_hi IS NOT NULL)
ORDER BY capture_id, idx
"""


def solve(con) -> list[dict]:
    mobs: dict[tuple, list[tuple]] = defaultdict(list)
    for zone, name, level, cid, idx, elo, ehi, dlo, dhi in store.rows(con, SQL):
        mobs[zone, name, level].append((cid, idx, elo, ehi, dlo, dhi))
    out = []
    for (zone, name, level), checks in sorted(mobs.items()):
        for stat, at, assumes in (("evasion", 2, EVASION), ("defense", 4, DEFENSE)):
            got = [c for c in checks if c[at] is not None or c[at + 1] is not None]
            if got:
                out.append(_bound(zone, name, level, stat, got, at, assumes))
    return out


def _bound(zone, name, level, stat, checks, at, assumes) -> dict:
    lows = [c for c in checks if c[at] is not None]
    highs = [c for c in checks if c[at + 1] is not None]
    lo = max((c[at] for c in lows), default=None)
    hi = min((c[at + 1] for c in highs), default=None)
    proofs = [
        lens(c[0], c[1]) for c in (*(c for c in lows if c[at] == lo), *(c for c in highs if c[at + 1] == hi))
    ]
    caps = len({c[0] for c in checks})
    meet = lo is not None and hi is not None
    if (
        lo is not None and hi is not None and lo > hi
    ):  # the replies disagree: a mid-fight change, or a reading the rule took as fresh
        return row(zone, name, level, stat, "check", BOUND, lo=lo, hi=hi, n=len(checks), captures=caps,
                   bar=BAR, sufficient=False, proofs=proofs,
                   assumes=assumes + "; these replies disagree (least above greatest)")  # fmt: skip
    exact = stat == "evasion" and lo is not None and lo == hi
    return row(zone, name, level, stat, "check", EXACT if exact else BOUND, est=lo if exact else None, lo=lo,
               hi=hi, n=len(checks), captures=caps, bar=BAR, sufficient=meet and len(checks) >= BAR,
               proofs=proofs, assumes=assumes)  # fmt: skip
