"""Controlled captures that would settle a stat: the research's standing list, each mob_stats row close to
its bar, and each row past its bar that only bounds the stat on one side."""

RESEARCH = (
    (None, "", None, "evasion", "hit_rate_lc",
     "A normal mob at equal level: step accuracy by 1 or 2 with /checkparam and /check after each step at"
     " both evasion tier edges, then 1,000 or more swings at a rechecked accuracy from five levels below it."
     " Settles the hit rate's level term (8% or 10% for five levels)."),
    (77, "Alexander", 80, "chr", "blue_magic",
     "Eyes On Me, or Cursed Sphere for INT, at 3 or more CHR or INT values in one gear set, the capture"
     " started before zoning so the weather is known. Settles CHR 82 against base 77 and the level"
     " constant, and whether weather makes the 0.9 damage band."),
    (None, "", None, "agi", "crit_rate",
     "One character with no Crit+ gear, on a mob of known AGI, at dDEX 5, 8, 11, and 14. Settles BG's +1%"
     " from dDEX 7 against FFO's flat 5% to dDEX 10."),
    (77, "Raubahn", 80, "attack", "melee",
     "Hits taken at player levels 75, 78, and 80, same defense and VIT, defense near attack / 1.6 to attack"
     " / 1.35 where the least hit is the base. Pins the monster-side level term (0.05 or 12/256 a level)."),
    (None, "", None, "evasion", "check",
     "Any capture using /check: run /checkparam just before it. Each pair is an exact evasion bound."),
)  # fmt: skip
# Defense rides the same replies as evasion but reads attack, not accuracy.
DEFENSE = {
    "near": "/check at attacks on both sides of its defense tier edges, the status update fresh",
    "open": "/check at an attack that reads the other defense tier edge, the status update fresh",
}
NEAR = {
    "check": "/checkparam, then /check, at accuracies on both sides of its evasion tier edges",
    "hit_rate": "{more} more swings at a /checkparam run after every gear or buff change",
    "hit_rate_lc": "{more} more swings at a /checkparam run after every gear or buff change",
    "crit_rate": "{more} more landed swings, no crit effects, on a job other than THF, DNC, MNK, NIN, or WAR",
    "melee": "{more} more hits taken with no Stoneskin or Phalanx, defense shown by /checkparam",
    "quickdraw": "another unresisted Quick Draw from the same shooter and outfit",
    "blue_magic": "{more} more unresisted casts at another value of the spell's stat, same gear",
    "nuke": "{more} more unresisted nukes at another INT, same gear",
}


OPEN = {
    "check": "/check at an accuracy that reads the other tier edge, with /checkparam just before",
    "hit_rate": "swings at another accuracy, where the hit rate is well under 95%",
    "hit_rate_lc": "swings at another accuracy, where the hit rate is well under 95%",
    "crit_rate": "landed swings at another DEX, across the dDEX 40 to 50 ramp",
    "melee": "hits taken at another defense, defense shown by /checkparam",
    "blue_magic": "casts at another value of the spell's stat, same gear",
}


def solve(stats: list[dict]) -> list[dict]:
    out = [{"zone_id": z, "mob_name": m, "level": lv, "stat": s, "method": me, "kind": "research", "have": 0,
            "bar": 0, "capture": c} for z, m, lv, s, me, c in RESEARCH]  # fmt: skip
    for r in stats:
        if r["sufficient"] and (r["lo"] is None) != (r["hi"] is None) and r["method"] in OPEN:
            advice = DEFENSE["open"] if r["stat"] == "defense" else OPEN[r["method"]]
            out.append({"zone_id": r["zone_id"], "mob_name": r["mob_name"], "level": r["level"],
                        "stat": r["stat"], "method": r["method"], "kind": "open", "have": r["n"],
                        "bar": r["bar"], "capture": advice})  # fmt: skip
            continue
        if (
            r["sufficient"] or not r["bar"] <= 2 * r["n"] < 2 * r["bar"]
        ):  # near: half its bar or more, short of it
            continue
        more = max(1, r["bar"] - r["n"])
        out.append({"zone_id": r["zone_id"], "mob_name": r["mob_name"], "level": r["level"],
                    "stat": r["stat"], "method": r["method"], "kind": "near_bar", "have": r["n"],
                    "bar": r["bar"],
                    "capture": DEFENSE["near"] if r["stat"] == "defense"
                    else NEAR.get(r["method"], "{more} more samples").format(more=more)})  # fmt: skip
    return out
