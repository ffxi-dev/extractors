"""A mob's attack, bounded by the hits the recorder took (melee): every normal hit must lie within the
monster pDIF bounds at the attack over the recorder's defense, for some base damage per VIT."""

import math
from collections import defaultdict

from ffxi_extractors import store
from ffxi_extractors.mobstats.common import BOUND, FLAGGED, lens, row

BAR = 100  # normal hits within the model's ratios
LEAST = 30  # hits a candidate attack must be judged on
JUDGED = 0.8  # and the share of the mob's hits within the curves' ratios at it: the rest cannot argue
LO_R, HI_R = 0.8, 1.75  # the ratios the curves cover, a little past the guide's 1.6
PER_LEVEL = 0.05  # ratio the mob gains a level above the recorder: the guide's fit
ASSUMES = ("Monster pDIF bounds from Project Bluffalo's research as a retail research guide transcribes"
           " them (ratios 0.8 to 1.75 only), then a 1.00 to 1.05 second roll; +0.05 ratio a level the mob"
           " is above the recorder (the guide's fit, unconfirmed); one unknown base damage per recorder VIT;"
           " defense and VIT from a reading no gear or effect change followed; hits under Stoneskin,"
           " Phalanx, Sentinel, Invincible, Perfect Defense, or Rampart left out; damage taken gear not"
           " modeled")  # fmt: skip
SQL = f"""
SELECT zone_id, attacker_name, attacker_level, target_level, target_vit,
  coalesce(checked_defense, target_defense) AS def, count() AS n, min(damage) AS lo, max(damage) AS hi,
  groupUniqArray(capture_id) AS caps,
  argMin(concat(capture_id, '#', toString(idx)), damage) AS low_proof,
  argMax(concat(capture_id, '#', toString(idx)), damage) AS high_proof
FROM melee
WHERE {FLAGGED} AND attacker_is_mob AND target_is_recorder AND outcome = 1 AND damage > 0 AND status_fresh
  AND NOT reduced AND attacker_name IS NOT NULL AND attacker_level IS NOT NULL
  AND target_level IS NOT NULL AND target_vit IS NOT NULL AND def > 0
GROUP BY zone_id, attacker_name, attacker_level, target_level, target_vit, def
"""


def lower(r: float) -> float:
    if r < 1.35:
        return 0.25 + 827 / 1024 * (r - 0.4)
    return 1.0 if r <= 1.6 else 1 + 1120 / 1024 * (r - 1.59)


def upper(r: float) -> float:
    if r < 1.2:
        return 1 + 1127 / 1024 * (r - 0.8)
    if r < 1.5:
        return 1474 / 1024 + 1105 / 1024 * (r - 1235 / 1024)
    return 1803 / 1024 + 1070 / 1024 * (r - 1.5)


def least(base: int, r: float) -> int:
    return math.floor(base * lower(r))


def most(base: int, r: float) -> int:
    return math.floor(math.floor(base * upper(r)) * 1.05)


def bases(r: float, lo: int, hi: int) -> tuple[int, int]:
    """The base damages whose bounds at ratio r hold a row's least and greatest hit: an interval, since both
    bounds grow with the base."""
    b_lo = max(1, math.ceil(math.ceil(hi / 1.05) / upper(r)) - 2)
    while most(b_lo, r) < hi:
        b_lo += 1
    b_hi = math.ceil((lo + 1) / lower(r)) + 2
    while b_hi > 0 and least(b_hi, r) > lo:
        b_hi -= 1
    return b_lo, b_hi


def solve(con) -> list[dict]:
    mobs: dict[tuple, dict[tuple, list[tuple]]] = defaultdict(lambda: defaultdict(list))
    for zone, name, mlv, plv, vit, df, n, lo, hi, caps, lp, hp in store.rows(con, SQL):
        mobs[zone, name, mlv][plv, vit].append((df, n, lo, hi, caps, lp, hp, PER_LEVEL * max(0, mlv - plv)))
    out = []
    for (zone, name, level), groups in sorted(mobs.items()):
        rows_ = [r for g in groups.values() for r in g]
        n = sum(r[1] for r in rows_)
        caps = len({c for r in rows_ for c in r[4]})
        top = min(int(max((HI_R - r[7]) * r[0] for r in rows_)), 6000)
        grid = range(max(1, int(min((LO_R - r[7]) * r[0] for r in rows_))), top + 1)
        judged = {a: _fits(a, groups) for a in grid}
        fits = [a for a, ok in judged.items() if ok]
        used = max((sum(r[1] for r in rows_ if LO_R < a / r[0] + r[7] < HI_R) for a in fits), default=0)
        proofs = [lens(*p.split("#")) for r in sorted(rows_, key=lambda r: -r[1])[:1] for p in (r[5], r[6])]
        if not fits and False not in judged.values():  # too few hits within the curves' ratios to judge
            out.append(row(zone, name, level, "attack", "melee", BOUND, n=n, captures=caps, bar=BAR,
                           sufficient=False, proofs=proofs, assumes=ASSUMES))  # fmt: skip
            continue
        if not fits:
            out.append(row(zone, name, level, "attack", "melee", BOUND, n=n, captures=caps, bar=BAR,
                           sufficient=False, proofs=proofs,
                           assumes=ASSUMES + "; no attack fits every hit the curves can judge: a damage cut"
                           " the packets do not show, hits below ratio 0.8 read as within it, or another"
                           " model"))  # fmt: skip
            continue
        lo = None if fits[0] == grid[0] else fits[0]
        hi = None if fits[-1] == grid[-1] else fits[-1]
        out.append(row(zone, name, level, "attack", "melee", BOUND, lo=lo, hi=hi, n=used, captures=caps,
                       bar=BAR, sufficient=(lo is not None or hi is not None) and used >= BAR,
                       assumes=ASSUMES, proofs=proofs))  # fmt: skip
    return out


def _fits(attack: int, groups: dict[tuple, list[tuple]]) -> bool | None:
    """Whether every VIT group has one base damage that holds all its hits at this attack; None when fewer
    than LEAST hits, or under JUDGED of them, lie within the curves' ratios to judge it on."""
    judged, ok, total = 0, True, 0
    for rows_ in groups.values():
        b_lo, b_hi = 1, 1 << 30
        for df, n, lo, hi, _, _, _, corr in rows_:
            total += n
            r = attack / df + corr
            if not LO_R < r < HI_R:
                continue
            judged += n
            a, b = bases(r, lo, hi)
            b_lo, b_hi = max(b_lo, a), min(b_hi, b)
        ok = ok and b_lo <= b_hi
    return ok if judged >= max(LEAST, JUDGED * total) else None
