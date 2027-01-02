"""mobstats.fill: each mob's estimated stats from every method, with its label, samples, bar, assumptions,
and proofs, and the captures that would settle a stat. The worked numbers are the research's: a Fomor's
/check edges meet at evasion 316; Raubahn's 381 of 430 swings at accuracy 371, five levels under him,
read evasion 322 (318 to 328) at BG's -2% a level; the guide's five DEX rows read AGI 69."""

from conftest import rows
from fill import put

from ffxi_extractors import mobstats

ZONE = 77


def checks(*rows_):
    base = {"client_version": "v", "zone_id": 25, "mob_name": "Fomor Beastmaster", "level": 80,
            "accuracy_fresh": True, "attack_fresh": True}  # fmt: skip
    return [{**base, "capture_id": "a", "idx": i, "ts_ms": i, **r} for i, r in enumerate(rows_)]


def by(stats, stat, method):
    (got,) = [r for r in stats if r["stat"] == stat and r["method"] == method]
    return got


def test_check_bounds_meet_in_an_exact_evasion(con):
    put(con, "check_results", checks(
        {"evasion": "neutral", "accuracy": 286, "evasion_lo": 277, "evasion_hi": 316,
         "defense": "low", "attack": 400, "defense_hi": 319},
        {"evasion": "high", "accuracy": 285, "evasion_lo": 316},
    ))  # fmt: skip
    stats, _ = mobstats.solve(con)
    eva = by(stats, "evasion", "check")
    (want,) = [w for w in mobstats.solve(con)[1] if w["kind"] == "open"]  # the defense bound, above only
    assert want["stat"] == "defense" and "attack" in want["capture"] and "accuracy" not in want["capture"]
    assert (eva["label"], eva["est"], eva["lo"], eva["hi"], eva["n"], eva["sufficient"]) == (
        "exact fit", 316, 316, 316, 2, True)  # fmt: skip
    assert eva["proofs"] == ["https://lens.sruon.dev/c/a#packet=0", "https://lens.sruon.dev/c/a#packet=1"]
    dfn = by(stats, "defense", "check")
    # A low defense reply bounds it above only, and that bound stands.
    assert (dfn["label"], dfn["est"], dfn["lo"], dfn["hi"], dfn["sufficient"]) == (
        "bound",
        None,
        None,
        319,
        True,
    )


def test_checks_that_disagree_are_a_bound_below_the_bar(con):
    put(
        con,
        "check_results",
        checks({"evasion": "low", "evasion_hi": 300}, {"evasion": "high", "evasion_lo": 330}),
    )
    eva = by(mobstats.solve(con)[0], "evasion", "check")
    assert (eva["label"], eva["lo"], eva["hi"], eva["sufficient"]) == ("bound", 330, 300, False)
    assert "disagree" in eva["assumes"]


def swings(n, landed, acc, plv=75, mlv=80, name="Raubahn", start=0, **kw):
    base = {"client_version": "v", "zone_id": ZONE, "target_name": name, "target_mob_level": mlv,
            "recorder_level": plv, "accuracy": acc, "accuracy_fresh": True, "by_recorder": True, "hand": 0,
            "attacker_id": 1, "recorder_job": "SAM", "status_fresh": True, "crit_boosted": False}  # fmt: skip
    return [{**base, "capture_id": "h", "idx": start + i, "ts_ms": start + i,
             "outcome": 1 if i < landed else 15, **kw} for i in range(n)]  # fmt: skip


def test_hit_rate_below_the_mob_reads_the_research_evasion(con):
    put(con, "melee", [*swings(430, 381, 371), *swings(45, 41, 368, start=1000)])
    eva = by(mobstats.solve(con)[0], "evasion", "hit_rate_lc")
    assert (eva["label"], eva["est"], eva["lo"], eva["hi"], eva["n"]) == (
        "statistical range",
        322,
        318,
        328,
        475,
    )
    assert not eva["sufficient"]  # 475 of the 500 the bar needs
    assert "-2% a level" in eva["assumes"]


def test_hit_rate_at_the_cap_is_a_bound(con):
    put(con, "melee", swings(600, 598, 900, plv=99, mlv=80, name="Trash"))
    eva = by(mobstats.solve(con)[0], "evasion", "hit_rate")
    assert (eva["label"], eva["est"], eva["lo"], eva["sufficient"]) == ("bound", None, None, True)
    assert eva["hi"] is not None  # only an upper edge: it may be any lower, and the wanted list says so
    (want,) = [w for w in mobstats.solve(con)[1] if w["kind"] == "open"]
    assert (want["mob_name"], want["stat"], want["have"], want["capture"]) == (
        "Trash", "evasion", 600,
        "swings at another accuracy, where the hit rate is well under 95%")  # fmt: skip


def crit_swings(dex, crits, landed, start):
    return [{"capture_id": "h", "idx": start + i, "ts_ms": start + i, "client_version": "v", "zone_id": ZONE,
             "target_name": "Raubahn", "target_mob_level": 80, "by_recorder": True, "attacker_id": 1,
             "recorder_job": "DRG", "status_fresh": True, "dex": dex, "outcome": 67 if i < crits else 1,
             "crit": i < crits, "crit_boosted": False, "hand": 0} for i in range(landed)]  # fmt: skip


def test_crit_rate_reads_the_guides_agi(con):
    guide = ((74, 88, 942), (110, 89, 533), (115, 132, 659), (120, 134, 539), (130, 131, 501))
    put(con, "melee", [r for k, (d, c, n) in enumerate(guide) for r in crit_swings(d, c, n, 10_000 * k)])
    agi = by(mobstats.solve(con)[0], "agi", "crit_rate")
    assert (agi["label"], agi["est"], agi["sufficient"]) == ("statistical range", 69, True)
    assert agi["lo"] <= 68 and 70 <= agi["hi"] <= 72


def test_crit_rate_leaves_out_jobs_and_effects_that_raise_it(con):
    put(con, "melee", [
        *[{**r, "recorder_job": "THF"} for r in crit_swings(110, 50, 200, 0)],
        *[{**r, "crit_boosted": True} for r in crit_swings(110, 50, 200, 1000)],
        *crit_swings(110, 10, 50, 2000),
    ])  # fmt: skip
    agi = by(mobstats.solve(con)[0], "agi", "crit_rate")
    assert (agi["n"], agi["est"], agi["sufficient"]) == (50, None, False)  # under 100 landed: not fit


def hits(df, damages, start, vit=90, plv=80):
    return [{"capture_id": "h", "idx": start + i, "ts_ms": start + i, "client_version": "v", "zone_id": ZONE,
             "attacker_name": "Raubahn", "attacker_level": 80, "attacker_is_mob": True,
             "target_is_recorder": True, "target_level": plv, "target_vit": vit, "target_defense": df,
             "status_fresh": True, "reduced": False, "outcome": 1, "damage": d}
            for i, d in enumerate(damages)]  # fmt: skip


def test_hits_taken_bound_the_attack(con):
    # Attack 541, base 124, at equal level: DEF 390 spans 124 to 212, DEF 616 spans 78 to 140.
    high = [124, 212, *[150] * 58]
    low = [78, 140, *[100] * 58]
    put(con, "melee", [*hits(390, high, 0), *hits(616, low, 1000)])
    att = by(mobstats.solve(con)[0], "attack", "melee")
    assert att["label"] == "bound" and att["sufficient"] and att["n"] == 120
    assert att["lo"] <= 541 <= att["hi"] and att["hi"] - att["lo"] < 40


def test_a_hit_no_attack_allows_says_so(con):
    """Past its bar with no value fitting, the row is no near-bar want: prod read "1 more hits taken"."""
    # 124 at DEF 390 sets the base at most 124, so 30 at DEF 616 is below any floor it allows there.
    put(con, "melee", [*hits(390, [124, 212, *[150] * 58], 0), *hits(616, [30, 140, *[100] * 58], 1000)])
    att = by(mobstats.solve(con)[0], "attack", "melee")
    assert (att["lo"], att["hi"], att["sufficient"]) == (None, None, False)
    assert "no attack fits every hit" in att["assumes"]
    assert [w for w in mobstats.solve(con)[1] if w["kind"] != "research"] == []


def test_quickdraw_mdb_and_the_wanted_list(con):
    put(con, "quickdraw_mdb", [
        {"zone_id": 182, "mob_name": "Lady Lilith", "est": 50, "lo": 50, "hi": 50, "shots": 5, "exact": 5,
         "unexplained": 0, "captures": 2, "post_patch": 0, "ambiguous": False, "proofs": ["p"]},
        {"zone_id": 32, "mob_name": "Ultima", "est": 14, "lo": 14, "hi": 114, "shots": 1, "exact": 1,
         "unexplained": 0, "captures": 1, "post_patch": 1, "ambiguous": True, "proofs": []},
    ])  # fmt: skip
    put(con, "melee", swings(300, 250, 371))  # 300 of 500 swings: near the bar
    assert mobstats.fill(con) == (3, 7)
    got = rows(
        con,
        "SELECT mob_name, label, est, lo, hi, sufficient FROM mob_stats WHERE stat = 'mdb' ORDER BY mob_name",
    )
    assert got == [("Lady Lilith", "exact fit", 50, 50, 50, True), ("Ultima", "bound", None, 14, 114, False)]
    assert rows(con, "SELECT assumes LIKE '%damage taken%' FROM mob_stats WHERE mob_name = 'Ultima'") == [
        (1,)
    ]
    near = rows(con, "SELECT mob_name, stat, method, have, bar, capture FROM mob_stats_wanted"
                     " WHERE kind = 'near_bar' ORDER BY mob_name")  # fmt: skip
    assert rows(con, "SELECT count() FROM mob_stats_wanted WHERE kind = 'open'") == [(0,)]
    assert near == [("Raubahn", "evasion", "hit_rate_lc", 300, 500,
                     "200 more swings at a /checkparam run after every gear or buff change"),
                    ("Ultima", "mdb", "quickdraw", 1, 2,
                     "another unresisted Quick Draw from the same shooter and outfit")]  # fmt: skip
    assert rows(con, "SELECT count() FROM mob_stats_wanted WHERE kind = 'research'") == [(5,)]


def test_flagged_captures_stay_out(con):
    put(con, "capture_trust", [{"capture_id": "h", "trust": "flagged", "at": 0}])
    put(con, "melee", swings(430, 381, 371))
    assert mobstats.solve(con)[0] == []


def cast(i, spell, stat, damage, day=3, weather=0, **kw):
    # Windsday (3) touches neither dark, thunder, nor water.
    return {"capture_id": "b", "idx": i, "ts_ms": i, "client_version": "v", "actor_id": 1,
            "target_id": 2, "mob_name": "Alexander", "zone_id": ZONE, "mob_level": 80, "spell_id": spell,
            "kind": "blue_magic",
            "message": 2, "damage": damage, "recorder": True, "job": "BLU", "job_level": 99,
            "int": stat if spell == 544 else 90, "mnd": stat if spell == 644 else 90,
            "chr": stat if spell == 557 else 90, "stats_fresh": True, "vana_day": day,
            "weather_id": weather, "outfit_ms": None, "mab_buffs": [], **kw}  # fmt: skip


def twice(start, spell, table):
    return [cast(start + 10 * k + j, spell, x, y) for k, (x, y) in enumerate(table) for j in range(2)]


def test_blue_magic_reads_the_guides_alexander(con):
    mind = ((82, 104), (83, 105), (84, 107), (86, 108), (91, 114), (96, 119))
    sphere = ((82, 54), (84, 55), (85, 56), (86, 56), (87, 58), (88, 58), (89, 59), (94, 63), (105, 69))
    eyes = ((79, 140), (86, 148), (92, 155), (99, 164))
    put(con, "magic_casts", [*twice(0, 644, mind), *twice(1000, 544, sphere), *twice(2000, 557, eyes),
                             cast(3000, 557, 79, 126), cast(3001, 557, 79, 126)])  # fmt: skip
    stats, _ = mobstats.solve(con)
    got = {r["stat"]: r for r in stats if r["method"] == "blue_magic"}
    # K is unknown here (the guide knew Alexander's 0.5 from earlier tests), so the series pin less than the
    # guide's fits did, and always around its values: MND 82, INT 55, CHR 82.
    assert {s: (r["label"], r["n"], r["sufficient"]) for s, r in got.items()} == {
        "mnd": ("model fit", 6, True), "int": ("model fit", 9, True),
        "chr": ("model fit", 4, True)}  # fmt: skip
    assert "not all between" in got["mnd"]["assumes"]  # 77 to 84, or 127 to 144 under the lower slope
    for stat, guide in (("mnd", 82), ("int", 55), ("chr", 82)):
        assert got[stat]["lo"] <= guide <= got[stat]["hi"], stat
    assert (got["int"]["lo"], got["int"]["hi"]) == (53, 56)


def test_blue_magic_leaves_out_casts_a_day_could_raise(con):
    # Darksday (7) and dark weather (18) can raise Eyes On Me; lone casts never count as unresisted.
    put(con, "magic_casts", [*[cast(i, 557, 79 + i, 140, day=7) for i in range(4)],
                             *[cast(10 + i, 557, 79 + i, 140, weather=18) for i in range(4)],
                             cast(20, 557, 86, 148), cast(21, 557, 92, 155)])  # fmt: skip
    (eyes,) = [r for r in mobstats.solve(con)[0] if r["method"] == "blue_magic"]
    assert (eyes["est"], eyes["lo"], eyes["hi"], eyes["n"], eyes["sufficient"]) == (
        None,
        None,
        None,
        0,
        False,
    )


def test_blue_magic_under_99_tries_the_level_constant(con):
    # A level 75 BLU's Eyes On Me at FFO's level constant 0.83 on a CHR 82 mob, K 0.5.
    from ffxi_extractors.mobstats.magic import raw

    table = [(x, int(raw(557, 75, x, 82, 0.83) * 0.5)) for x in (79, 86, 92, 99)]
    put(con, "magic_casts", [{**r, "job_level": 75} for r in twice(0, 557, table)])
    (chr_,) = [r for r in mobstats.solve(con)[0] if r["method"] == "blue_magic"]
    assert chr_["label"] == "model fit" and chr_["lo"] <= 82 <= chr_["hi"]
    assert "0.5 to 1" in chr_["assumes"]
