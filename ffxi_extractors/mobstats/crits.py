"""AGI from the recorder's critical hit rate (melee): its landed swings at a fresh DEX, fit over integer AGI
by binomial likelihood, each recorder's own baseline rate (merits, gear) profiled out."""

import math
from collections import defaultdict

from ffxi_extractors import store
from ffxi_extractors.mobstats.common import BOUND, FLAGGED, RANGE, interval, lens, row

BAR = 500  # landed swings
LEAST = 100  # landed swings before a mob is fit at all
BASELINES = range(5, 16)  # a recorder's rate at dDEX 6 or less, in percent: 5 natural, merits and gear above
# Jobs whose traits or abilities raise crit rate or force crits, left out: THF (Sneak and Trick Attack), DNC
# (flourishes), MNK (Impetus), NIN (Innin), WAR (Warrior's Charge, Mighty Strikes).
JOBS = ("THF", "DNC", "MNK", "NIN", "WAR")
ASSUMES = ("BG Wiki dDEX table: +0% to dDEX 6, +1 at 7 to 13, +2 to 19, +3 to 29, +4 to 39, dDEX - 35 from 40"
           " to 50, +15 past (FFO reads a flat 5% to dDEX 10); each recorder's own baseline between 5% and"
           " 15% profiled out; DEX from a status update no gear or effect change followed; THF, DNC, MNK,"
           " NIN, WAR, and swings under crit effects left out; no level correction on crit rate (neither"
           " wiki names one)")  # fmt: skip
SQL = f"""
SELECT zone_id, target_name, target_mob_level, attacker_id, recorder_job, dex, count() AS landed,
  countIf(crit) AS crits, groupUniqArray(capture_id) AS caps,
  argMin(concat(capture_id, '#', toString(idx)), idx) AS proof
FROM melee
WHERE {FLAGGED} AND by_recorder AND status_fresh AND dex > 0 AND outcome IN (1, 67) AND NOT crit_boosted
  AND recorder_job NOT IN {JOBS} AND target_name IS NOT NULL AND target_mob_level IS NOT NULL
GROUP BY zone_id, target_name, target_mob_level, attacker_id, recorder_job, dex
"""


def bonus(ddex: int) -> int:
    """BG Wiki's dDEX crit bonus, in percent."""
    if ddex < 7:
        return 0
    if ddex <= 50:
        return next(b for top, b in ((13, 1), (19, 2), (29, 3), (39, 4), (50, ddex - 35)) if ddex <= top)
    return 15


def solve(con) -> list[dict]:
    mobs: dict[tuple, dict[tuple, list[tuple]]] = defaultdict(lambda: defaultdict(list))
    seen: dict[tuple, list] = defaultdict(list)
    for zone, name, level, who, job, dex, landed, crits, caps, proof in store.rows(con, SQL):
        mobs[zone, name, level][who, job].append((dex, landed, crits))
        seen[zone, name, level].append((landed, caps, proof))
    out = []
    for key, groups in sorted(mobs.items()):
        zone, name, level = key
        n = sum(s[0] for s in seen[key])
        caps = len({c for s in seen[key] for c in s[1]})
        proofs = [lens(*s[2].split("#")) for s in sorted(seen[key], key=lambda s: -s[0])[:3]]
        if n < LEAST:
            out.append(row(zone, name, level, "agi", "crit_rate", RANGE, n=n, captures=caps, bar=BAR,
                           sufficient=False, assumes=ASSUMES, proofs=proofs))  # fmt: skip
            continue
        dexes = [d for g in groups.values() for d, _, _ in g]
        grid = range(max(0, min(dexes) - 52), max(dexes) - 5)

        def ll(agi, groups=groups):
            return sum(max(_ll(g, agi, b) for b in BASELINES) for g in groups.values())

        est, lo, hi = interval(grid, ll)
        closed, bounded = lo is not None and hi is not None, lo is not None or hi is not None
        out.append(row(zone, name, level, "agi", "crit_rate", RANGE if closed else BOUND,
                       est=est if closed else None, lo=lo, hi=hi, n=n, captures=caps, bar=BAR,
                       sufficient=bounded and n >= BAR, assumes=ASSUMES, proofs=proofs))  # fmt: skip
    return out


def _ll(group: list[tuple], agi: int, base: int) -> float:
    total = 0.0
    for dex, landed, crits in group:
        p = (base + bonus(dex - agi)) / 100
        total += crits * math.log(p) + (landed - crits) * math.log(1 - p)
    return total
