"""Each mob's Magic Defense Bonus, estimated from Quick Draw damage.

Quick Draw is unresisted magic damage: damage = floor(floor(floor(S * (1 + F)) * (100 + MAB)
/ (100 + MDB)) / R), with S the shooter's base (weapon and bullet DMG doubled, job points, Magic
Damage on main and sub), F the day and weather bonus (plus or minus 10 percent, 25 for double
weather, each applying at random), MAB the shooter's Magic Atk. Bonus, MDB the mob's Magic
Defense Bonus, and R a resist divisor of 1, 2, 4, 8, or 16. The order (day and weather floored
before the MAB step) and the main-and-sub Magic Damage term were validated shot by shot against
the archive; mobs other than notorious monsters carry no inherent MDB, which anchors the fit.

fill reads quickdraw_shots, groups the recorder's clean damage shots by shooter and outfit, and
within each group takes the damage value that is the maximum against the most mobs as the MDB 0
anchor. Every (S, MAB) pair that explains the anchor mobs exactly is a calibration; each mob's
integer MDB then comes from the shots' exact integer fits, which in practice agree across every
surviving calibration. It writes quickdraw_mdb, one row per zone and mob with the estimate and
the range seen (a mob's MDB can change mid-fight), and quickdraw_fits, one row per solved shot
with its element and resist fraction, so per-element resist tiers can be read later.

Shots under a Magic Atk. Bonus effect of unknown size (quickdraw_shots.mab_buffs) are left out.
Since the 2025-08-12 version update Quick Draw obeys a mob's damage taken reduction, which this
cannot tell from MDB, so each row counts its shots since then.
"""

import os
from collections import Counter, defaultdict

from ffxi_extractors import store
from ffxi_extractors.extract import LENS

# The Vana'diel week, day 0 to 7, and each element's weak one, whose day or weather lowers damage.
DAYS = ("fire", "earth", "water", "wind", "ice", "thunder", "light", "dark")
WEAK = {"fire": "water", "water": "thunder", "thunder": "earth", "earth": "wind", "wind": "ice",
        "ice": "fire", "light": "dark", "dark": "light"}  # fmt: skip
# Each weather id's element and bonus: single weather 10 percent, double 25.
WEATHER = {4: ("fire", 0.1), 5: ("fire", 0.25), 6: ("water", 0.1), 7: ("water", 0.25),
           8: ("earth", 0.1), 9: ("earth", 0.25), 10: ("wind", 0.1), 11: ("wind", 0.25),
           12: ("ice", 0.1), 13: ("ice", 0.25), 14: ("thunder", 0.1), 15: ("thunder", 0.25),
           16: ("light", 0.1), 17: ("light", 0.25), 18: ("dark", 0.1), 19: ("dark", 0.25)}  # fmt: skip
TIERS = (1, 2, 4, 8, 16)  # resist divisors, 1/16 observed on a low-level shooter
MDB_LO, MDB_HI = -30, 150  # Frazzle or Magic Def. Down make a mob read under 0
PATCH_MS = 1754956800000  # 2025-08-12: Quick Draw obeys mob damage taken reduction since
ANCHORS = 3  # distinct mobs sharing the group's maximum, before the group calibrates
CALIBRATIONS = 256  # (S, MAB) pairs a mob is checked against, at most; sampled evenly past that

SHOTS_SQL = """
SELECT capture_id, idx, ts_ms, actor_id, zone_id, mob_name, element, toInt64(damage) AS damage,
  vana_day, weather_id, gear_hash
FROM quickdraw_shots
WHERE recorder AND message = 110 AND damage > 0 AND mob_name IS NOT NULL AND gear_hash IS NOT NULL
  AND empty(mab_buffs)
  AND capture_id NOT IN (SELECT capture_id FROM capture_trust FINAL WHERE trust = 'flagged')
ORDER BY capture_id, idx
"""

MDB_COLUMNS = ("zone_id", "mob_name", "est", "lo", "hi", "shots", "exact", "unexplained",
               "captures", "post_patch", "ambiguous", "proofs")  # fmt: skip
FIT_COLUMNS = ("capture_id", "idx", "ts_ms", "zone_id", "mob_name", "element", "damage", "s",
               "mab", "f", "resist", "mdb", "exact", "post_patch")  # fmt: skip


def factors(element: str, vana_day: int, weather_id: int | None) -> tuple[float, ...]:
    """The day and weather multipliers a shot may have rolled: none, the day's, the weather's, both."""
    day = DAYS[vana_day]
    df = 0.1 if day == element else -0.1 if day == WEAK[element] else 0.0
    kind, size = WEATHER.get(weather_id or 0, ("", 0.0))
    wf = size if kind == element else -size if kind == WEAK[element] else 0.0
    return tuple(sorted({0.0, df, wf, round(df + wf, 3)}))


def explain(damage: int, s: int, mab: int, fs: tuple[float, ...]) -> dict[int, tuple[float, int]]:
    """Every MDB that predicts the damage exactly under some factor and resist divisor, each with the
    least-resisted (f, divisor) that does."""
    out: dict[int, tuple[float, int]] = {}
    for f in fs:
        num = int(s * (1 + f)) * (100 + mab)
        for div in TIERS:
            for y in range(damage * div, damage * div + div):  # floor(y / div) = damage
                if y <= 0:
                    continue
                lo = max(num // (y + 1) + 1, 100 + MDB_LO)
                hi = min(num // y, 100 + MDB_HI)
                for d in range(lo, hi + 1):  # floor(num / d) = y
                    mdb = d - 100
                    if mdb not in out or (div, abs(f)) < (out[mdb][1], abs(out[mdb][0])):
                        out[mdb] = (f, div)
    return out


def calibrate(shots: list[dict]) -> tuple[list[tuple[int, int]], int] | None:
    """The group's (S, MAB) pairs that explain its anchor mobs at MDB 0, and the anchor value. The
    anchor is the damage that is the maximum against the most mobs (ties to the larger), at least
    ANCHORS of them; a group without one gives no estimate."""
    maxima: dict[tuple, int] = {}
    for r in shots:
        key = (r["zone_id"], r["mob_name"])
        maxima[key] = max(maxima.get(key, 0), r["damage"])
    counts = Counter(maxima.values())
    peak, n = max(counts.items(), key=lambda kv: (kv[1], kv[0]))
    if n < ANCHORS:
        return None
    anchors = {mob for mob, m in maxima.items() if m == peak}
    checks = [r for r in shots if (r["zone_id"], r["mob_name"]) in anchors]
    cals = []
    for s in range(40, peak + 1):
        lo = -(-100 * peak // s)  # ceil: floor(s * (100 + mab) / 100) = peak
        hi = (100 * (peak + 1) - 1) // s
        for d in range(max(lo, 100), min(hi, 400) + 1):
            mab = d - 100
            if all(0 in explain(r["damage"], s, mab, r["fs"]) for r in checks):
                cals.append((s, mab))
    if not cals:
        return None
    if len(cals) > CALIBRATIONS:
        cals = cals[:: len(cals) // CALIBRATIONS + 1]
    return cals, peak


def solve(shots: list[dict]) -> tuple[list[dict], list[dict]]:
    """Every mob's estimate and every solved shot's fit, from the recorder shots SHOTS_SQL selects."""
    for r in shots:
        r["fs"] = factors(r["element"], r["vana_day"], r["weather_id"])
    groups = defaultdict(list)
    for r in shots:
        groups[(r["actor_id"], r["gear_hash"])].append(r)
    by_mob: dict[tuple, list[dict]] = defaultdict(list)
    fits: list[dict] = []
    for group in groups.values():
        got = calibrate(group)
        if not got:
            continue
        cals, _ = got
        mobs = defaultdict(list)
        for r in group:
            mobs[(r["zone_id"], r["mob_name"])].append(r)
        # Each calibration's view of each mob: the MDB values explaining the most shots, the least
        # resisted and least day-dependent first, and 50 unresisted over -25 at half.
        views: dict[tuple[int, int], dict[tuple, list[int]]] = {}
        totals: dict[tuple[int, int], int] = {}
        for s, mab in cals:
            per: dict[tuple, list[int]] = {}
            total = 0
            for mob, rows in mobs.items():
                count: Counter = Counter()
                cost: dict[int, list[float]] = defaultdict(lambda: [0.0, 0.0])
                for r in rows:
                    for mdb, (f, div) in explain(r["damage"], s, mab, r["fs"]).items():
                        count[mdb] += 1
                        cost[mdb][0] += div
                        cost[mdb][1] += abs(f)
                best = max(count.values(), default=0)
                ties = sorted(m for m, c in count.items() if c == best)
                if best >= 2:  # one shot cannot tell a resist from more MDB, so its ties stand
                    low = min((tuple(cost[m]) for m in ties), default=(0.0, 0.0))
                    ties = [m for m in ties if tuple(cost[m]) == low]
                    if any(m >= 0 for m in ties) and any(m < 0 for m in ties):
                        ties = [m for m in ties if m >= 0]
                per[mob] = ties
                total += best
            views[(s, mab)] = per
            totals[(s, mab)] = total
        s, mab = min(cals, key=lambda c: (-totals[c], c[1], c[0]))
        for mob, rows in mobs.items():
            ties = views[(s, mab)][mob]
            # Judged across the calibrations that explain the mob at all: one explaining none of its
            # shots argues against itself, not for another MDB. The value the most agree on wins; a
            # spread of 2 or less across them is calibration slack, shown in lo and hi, while a wider
            # one (a resisted shot read as more MDB) marks the mob ambiguous.
            seen = [set(views[c][mob]) for c in cals if views[c][mob]]
            if not seen:
                continue
            union = set().union(*seen)
            support = Counter(m for one in seen for m in one)
            peak = max(support.values())
            agreed = sorted(m for m, n in support.items() if n == peak)
            est = agreed[0] if agreed[0] in ties or not ties else ties[0]
            ambiguous = max(union) - min(union) > 2
            rows_out = []
            for r in rows:
                cand = explain(r["damage"], s, mab, r["fs"])
                fit = est if est in cand else min(cand, key=lambda m: (abs(m - est), m), default=None)
                f, div = cand[fit] if fit is not None else (0.0, 1)
                rows_out.append({**r, "s": s, "mab": mab, "f": f, "resist": 1 / div, "mdb": fit,
                                 "exact": fit == est, "post_patch": r["ts_ms"] >= PATCH_MS})  # fmt: skip
            fits.extend(rows_out)
            by_mob[mob].append({"est": est, "ambiguous": ambiguous, "slack": sorted(union), "rows": rows_out})
    return [_mob_row(mob, parts) for mob, parts in sorted(by_mob.items())], fits


def _mob_row(mob: tuple, parts: list[dict]) -> dict:
    """One quickdraw_mdb row: the estimate of the part with the most exact shots, the range across
    every part and shot, and the counts summed. Parts are the same mob under different shooters or
    outfits; eras five years apart agreed in validation."""
    best = max(parts, key=lambda p: (sum(r["exact"] for r in p["rows"]), len(p["rows"])))
    rows = [r for p in parts for r in p["rows"]]
    known = [r["mdb"] for r in rows if r["mdb"] is not None]
    known += [m for p in parts if not p["ambiguous"] for m in p["slack"]]
    exact = [r for r in rows if r["exact"]]
    proofs = sorted(f"{LENS}{r['capture_id']}#packet={r['idx']}" for r in (exact or rows)[:3])
    return {
        "zone_id": mob[0], "mob_name": mob[1], "est": best["est"],
        "lo": min(known, default=best["est"]), "hi": max(known, default=best["est"]),
        "shots": len(rows), "exact": len(exact),
        "unexplained": sum(r["mdb"] is None for r in rows),
        "captures": len({r["capture_id"] for r in rows}),
        "post_patch": sum(r["post_patch"] for r in rows),
        "ambiguous": any(p["ambiguous"] for p in parts) or len({p["est"] for p in parts}) > 1,
        "proofs": proofs,
    }  # fmt: skip


def fill(con) -> tuple[int, int]:
    """Estimate every mob's MDB from quickdraw_shots and swap the results into quickdraw_mdb and
    quickdraw_fits, whole: how many mobs and shots were written."""
    got = store.rows(con, SHOTS_SQL)
    keys = ("capture_id", "idx", "ts_ms", "actor_id", "zone_id", "mob_name", "element", "damage",
            "vana_day", "weather_id", "gear_hash")  # fmt: skip
    mdb_rows, fit_rows = solve([dict(zip(keys, r, strict=True)) for r in got])
    _swap(con, "quickdraw_mdb", MDB_COLUMNS, [[r[c] for c in MDB_COLUMNS] for r in mdb_rows])
    _swap(con, "quickdraw_fits", FIT_COLUMNS, [[r[c] for c in FIT_COLUMNS] for r in fit_rows])
    return len(mdb_rows), len(fit_rows)


def _swap(con, name: str, columns: tuple[str, ...], rows: list[list]) -> None:
    """The rows into the table, whole: built beside it and exchanged, so readers never see it part full."""
    tmp = f"{name}_next_{os.getpid()}"
    con.command(f"DROP TABLE IF EXISTS {tmp} SYNC")
    con.command(f"CREATE TABLE {tmp} AS {name}")
    if rows:
        con.insert(tmp, rows, column_names=list(columns))
    con.command(f"EXCHANGE TABLES {name} AND {tmp}")
    con.command(f"DROP TABLE {tmp} SYNC")
