"""Each mob's estimated stats, from every method the archive supports, into mob_stats and the captures that
would settle them into mob_stats_wanted, both whole. It generalizes quickdraw.fill: each method reads its
samples, fits the mob's value over integers, and writes a row with a label (exact fit, model fit,
statistical range, bound), the samples, the bar a page needs, what it assumes, and proofs.

- evasion and defense from /check replies (checks): exact evasion where bounds meet, defense a bound;
- evasion from hit rate (hitrate), the recorder at or above the mob's level, or below it under BG's
  -2% a level;
- AGI from critical hit rate (crits), each recorder's baseline profiled out;
- attack bounded by the hits the recorder took (attack);
- MDB from Quick Draw (mdb), quickdraw.fill's estimates.

Every sample comes from a reading of the recorder's stats that no gear or effect change followed
(facts/freshness.py). No method infers a job, rank, or species. VIT, ranged defense, STR, and intrinsic
damage stay out: uncontrolled play cannot support them."""

from ffxi_extractors import store
from ffxi_extractors.mobstats import attack, checks, crits, hitrate, magic, mdb, wanted

METHODS = (checks, hitrate, crits, attack, mdb, magic)
COLUMNS = tuple(c.name for c in store.MOB_STATS.columns)
WANTED = tuple(c.name for c in store.MOB_STATS_WANTED.columns)


def solve(con) -> tuple[list[dict], list[dict]]:
    stats = [r for m in METHODS for r in m.solve(con)]
    return stats, wanted.solve(stats)


def fill(con) -> tuple[int, int]:
    """Every method's rows into mob_stats and the wanted list into mob_stats_wanted, whole: how many of
    each."""
    stats, want = solve(con)
    store.swap(con, "mob_stats", COLUMNS, [[r[c] for c in COLUMNS] for r in stats])
    store.swap(con, "mob_stats_wanted", WANTED, [[r[c] for c in WANTED] for r in want])
    return len(stats), len(want)
