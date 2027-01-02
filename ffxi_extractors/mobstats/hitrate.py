"""Evasion from the recorder's hit rate (melee): its swings at a fresh /checkparam accuracy, grouped by the
mob and its level, fit by binomial likelihood over integer evasion."""

import math
from collections import defaultdict

from ffxi_extractors import store
from ffxi_extractors.mobstats.common import BOUND, FLAGGED, RANGE, interval, lens, row

BAR = 500  # swings: about plus or minus 5 evasion near a 75% hit rate
CAP, FLOOR = 95, 20  # BG Wiki Hit Rate: 99 for a one-handed main hand, 95 otherwise; 95 is the safe read
BASE = ("BG Wiki Hit Rate: 75% + floor((ACC - EVA) / 2), held within 20% and 95% (99% for a one-handed"
        " main hand, read as 95 here); each hand's accuracy from a /checkparam no gear or effect change"
        " followed")  # fmt: skip
LC = ("; the mob above the recorder's level: -2% a level (BG Wiki Hit Rate; BG's Level Difference Penalty"
      " counts one level fewer), zones without level correction not told apart")  # fmt: skip
SQL = f"""
SELECT zone_id, target_name, target_mob_level, recorder_level, accuracy, count() AS n,
  countIf(outcome != 15) AS landed, groupUniqArray(capture_id) AS caps,
  argMin(concat(capture_id, '#', toString(idx)), idx) AS proof
FROM melee
WHERE {FLAGGED} AND by_recorder AND accuracy_fresh AND accuracy > 0 AND hand IN (0, 1)
  AND outcome IN (1, 67, 15) AND target_name IS NOT NULL AND target_mob_level IS NOT NULL
  AND recorder_level IS NOT NULL
GROUP BY zone_id, target_name, target_mob_level, recorder_level, accuracy
"""
LOGS = {p: (math.log(p / 100), math.log(1 - p / 100)) for p in range(FLOOR, CAP + 1)}


def rate(acc: int, eva: int, penalty: int) -> int:
    return max(FLOOR, min(CAP, 75 + (acc - eva) // 2 - penalty))


def solve(con) -> list[dict]:
    mobs: dict[tuple, list[tuple]] = defaultdict(list)
    for zone, name, mlv, plv, acc, n, landed, caps, proof in store.rows(con, SQL):
        penalty = 2 * max(0, mlv - plv)
        method = "hit_rate_lc" if penalty else "hit_rate"
        mobs[zone, name, mlv, method].append((acc, penalty, n, landed, caps, proof))
    out = []
    for (zone, name, level, method), groups in sorted(mobs.items()):
        n = sum(g[2] for g in groups)
        caps = len({c for g in groups for c in g[4]})
        proofs = [lens(*g[5].split("#")) for g in sorted(groups, key=lambda g: -g[2])[:3]]
        assumes = BASE + (LC if method == "hit_rate_lc" else "")
        accs = [g[0] for g in groups]
        pen = max(g[1] for g in groups)
        grid = range(max(0, min(accs) - 42 - 2 * pen), max(accs) + 114)

        def ll(eva, groups=groups):
            total = 0.0
            for acc, penalty, tries, landed, _, _ in groups:
                hit, miss = LOGS[rate(acc, eva, penalty)]
                total += landed * hit + (tries - landed) * miss
            return total

        est, lo, hi = interval(grid, ll)
        closed, bounded = lo is not None and hi is not None, lo is not None or hi is not None
        out.append(row(zone, name, level, "evasion", method, RANGE if closed else BOUND,
                       est=est if closed else None, lo=lo, hi=hi, n=n, captures=caps, bar=BAR,
                       sufficient=bounded and n >= BAR, assumes=assumes, proofs=proofs))  # fmt: skip
    return out
