"""INT, MND, and CHR from Blue Magic damage (magic_casts), as a retail research guide solves them: a spell's
unresisted damage is floor(raw x K), raw = floor((base + floor(stat x WSC)) x fTP) + the dSTAT term, and K
folds every factor that multiplies the whole (elemental rank, MAB over MDB, affinity) into one unknown.
Within one caster, spell, mob, and outfit K holds still, so casts at two or more stat values leave only
the enemy stats for which one K explains every value exactly (the guide's 7A). Elemental nukes are kept
in magic_casts but not fit: their per-spell base and dINT tiers are not in the library yet."""

from collections import defaultdict

from ffxi_extractors import store
from ffxi_extractors.mobstats.common import BOUND, FLAGGED, MODEL, lens, row
from ffxi_extractors.quickdraw import factors

BAR = 3  # stat values: two fit many enemy stats, three rarely do
LEAST = 2  # casts at a stat value before its greatest counts as unresisted
# spell: (stat, element, base cap, WSC, fTP, slope above, slope below, half past) from the guide's
# workbook (Blue Magic master list) and Jimmayus's corrections: Eyes On Me's base 77 is the guide's
# proposal, extrapolated from Mind Blast's.
SPELLS = {
    557: ("chr", "dark", 77, 0.40, 2.625, 1.5, 1.0, None),  # Eyes On Me
    644: ("mnd", "thunder", 77, 0.30, 531 / 256, 1.5, 1.0, None),  # Mind Blast
    544: ("int", "water", 30, 0.30, 1.5, 1.0, 1.0, 46),  # Cursed Sphere: slope halves past dINT 46, cap 92
}
NAMES = {557: "Eyes On Me", 644: "Mind Blast", 544: "Cursed Sphere"}
# FFO's 属性攻撃系青魔法 scales the stat term by a level constant (0.83 at level 75) the guide's level 99
# model leaves out; under 99 it is one more unknown per group, tried over ALPHAS.
ALPHAS = tuple(a / 100 for a in range(50, 101))
ASSUMES = ("A retail research guide's Blue Magic model: floor(floor(floor((min(level + 2, cap) + floor(stat x"
           " WSC x a)) x fTP) + dSTAT term) x K), its constants for {spells}, K one unknown per caster,"
           " spell, mob, and outfit (from its last gear change); a 1 at level 99, under it FFO's level"
           " constant, unknown and tried from 0.5 to 1; the caster a BLU at a fresh status update, no"
           " watched Magic Atk. Bonus effect, no day or weather able to proc, magic bursts and area targets"
           " left out, each stat value's greatest damage of 2 or more taken as unresisted")  # fmt: skip
SQL = f"""
SELECT actor_id, spell_id, zone_id, mob_name, mob_level,
  concat(capture_id, '/', coalesce(toString(outfit_ms), '')) AS outfit, vana_day, weather_id, job_level,
  multiIf(spell_id = 557, chr, spell_id = 644, mnd, int) AS stat, damage, capture_id, idx
FROM magic_casts
WHERE {FLAGGED} AND recorder AND stats_fresh AND empty(mab_buffs) AND job = 'BLU' AND job_level > 0
  AND message = 2 AND spell_id IN {tuple(SPELLS)} AND mob_name IS NOT NULL AND mob_level IS NOT NULL
  AND stat > 0
"""


def raw(spell: int, level: int, x: int, enemy: int, alpha: float = 1.0) -> int:
    _, _, cap, wsc, ftp, above, below, half = SPELLS[spell]
    first = int((min(level + 2, cap) + int(x * wsc * alpha)) * ftp)
    d = x - enemy
    term = min(d, half + (d - half) * 0.5, 2 * half) if half is not None else d * (above if d >= 0 else below)
    return first + int(term // 1)


def feasible(spell: int, level: int, points: dict[int, int], enemy: int) -> bool:
    """Whether one K (and, under level 99, one level constant) gives floor(raw x K) = the damage at every
    stat value."""
    return any(_one_k(spell, level, points, enemy, a) for a in ((1.0,) if level >= 99 else ALPHAS))


def _one_k(spell: int, level: int, points: dict[int, int], enemy: int, alpha: float) -> bool:
    lo, hi = 0.0, float("inf")
    for x, y in points.items():
        r = raw(spell, level, x, enemy, alpha)
        if r <= 0:
            return False
        lo, hi = max(lo, y / r), min(hi, (y + 1) / r)
    return lo < hi


def solve(con) -> list[dict]:
    casts: dict[tuple, dict[int, list[tuple]]] = defaultdict(lambda: defaultdict(list))
    for who, spell, zone, name, mlv, outfit, day, weather, level, x, y, cid, idx in store.rows(con, SQL):
        if factors(SPELLS[spell][1], day, weather) != (0.0,):
            continue
        casts[(zone, name, mlv, SPELLS[spell][0], who, spell, outfit, level)][x].append((y, cid, idx))
    mobs: dict[tuple, list[tuple]] = defaultdict(list)
    for (zone, name, mlv, stat, _, spell, _, level), by_x in casts.items():
        points = {x: max(c[0] for c in cs) for x, cs in by_x.items() if len(cs) >= LEAST}
        proofs = [lens(*max(cs)[1:]) for x, cs in by_x.items() if x in points]
        mobs[zone, name, mlv, stat].append(
            (spell, level, points, proofs, {c[1] for cs in by_x.values() for c in cs})
        )
    out = []
    for (zone, name, mlv, stat), groups in sorted(mobs.items()):
        spells = ", ".join(sorted({NAMES[g[0]] for g in groups}))
        assumes = ASSUMES.format(spells=spells)
        used = [g for g in groups if len(g[2]) >= 2]
        n = sum(len(g[2]) for g in used)
        caps = len({c for g in groups for c in g[4]})
        proofs = [p for g in used for p in g[3]]
        if not used:
            seen = sum(len(g[2]) for g in groups)
            out.append(row(zone, name, mlv, stat, "blue_magic", MODEL, n=seen, captures=caps, bar=BAR,
                           sufficient=False, assumes=assumes, proofs=proofs))  # fmt: skip
            continue
        xs = [x for g in used for x in g[2]]
        grid = range(max(1, min(xs) - 150), max(xs) + 151)
        fits = [s for s in grid if all(feasible(sp, lv, pts, s) for sp, lv, pts, _, _ in used)]
        if not fits:
            out.append(row(zone, name, mlv, stat, "blue_magic", BOUND, n=n, captures=caps, bar=BAR,
                           sufficient=False, proofs=proofs,
                           assumes=assumes + "; no enemy stat fits every value: a resist read as full, a"
                           " changed K, or another model"))  # fmt: skip
            continue
        lo = None if fits[0] == grid[0] else fits[0]
        hi = None if fits[-1] == grid[-1] else fits[-1]
        closed, bounded = lo is not None and hi is not None, lo is not None or hi is not None
        if len(fits) < fits[-1] - fits[0] + 1:
            assumes += f"; {len(fits)} values fit from {fits[0]} to {fits[-1]}, not all between"
        out.append(row(zone, name, mlv, stat, "blue_magic", MODEL if closed else BOUND,
                       est=lo if closed and lo == hi else None, lo=lo, hi=hi, n=n, captures=caps, bar=BAR,
                       sufficient=bounded and n >= BAR, assumes=assumes, proofs=proofs))  # fmt: skip
    return out
