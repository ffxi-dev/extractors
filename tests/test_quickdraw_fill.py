"""quickdraw.fill: each mob's Magic Defense Bonus from Quick Draw damage. The solver's arithmetic is the
one validated shot by shot in the archive: S=578, MAB=170 predicts 1560 at MDB 0, 1714 on the shot's day,
1040 at Lady Lilith's MDB 50, and 1300 at Tenzen's 20."""

from conftest import rows
from fill import put

from ffxi_extractors import quickdraw

FIRE, NEUTRAL = 0, 1  # vana_day: Firesday boosts a fire shot, Earthsday touches nothing


def shot(i, mob, damage, day=NEUTRAL, ts=1700000000000, cap="a", actor=1, outfit=7):
    return {"capture_id": cap, "idx": i, "ts_ms": ts, "actor_id": actor, "zone_id": 100,
            "mob_name": mob, "element": "fire", "damage": damage, "vana_day": day,
            "weather_id": 0, "gear_hash": outfit}  # fmt: skip


def anchored(start=0, **kw):
    """Three mobs whose maximum is the group's 1560 (the MDB 0 anchor), and a fourth whose Firesday
    1714 pins the calibration."""
    mobs = ("A", "B", "C", "G", "A", "B", "C", "G")
    out = [shot(start + n, mob, 1560, **kw) for n, mob in enumerate(mobs)]
    return [*out, shot(start + 8, "G", 1714, day=FIRE, **kw)]


def by_mob(got):
    return {r["mob_name"]: r for r in got}


def test_the_anchor_group_solves_each_mobs_mdb_and_its_range():
    shots = anchored()
    shots += [shot(10 + n, "Lady Lilith", 1040) for n in range(3)]  # floor(578 * 270 / 150), thrice
    shots += [shot(20, "Tenzen", 1300)]  # floor(578 * 270 / 120)
    shots += [shot(30, "Omega", 1368), shot(31, "Omega", 1300), shot(32, "Omega", 1300)]  # 14, then 20
    shots += [shot(40, "Lady Lilith", 1040, ts=1760000000000)]  # since the 2025-08-12 patch
    mdb, fits = quickdraw.solve(shots)
    got = by_mob(mdb)
    assert {m: r["est"] for m, r in got.items()} == {
        "A": 0,
        "B": 0,
        "C": 0,
        "G": 0,
        "Lady Lilith": 50,
        "Tenzen": 20,
        "Omega": 20,
    }
    lilith = got["Lady Lilith"]
    # Identical repeated values also fit MDB -25 at half resist; the unresisted reading wins, cleanly.
    assert (lilith["ambiguous"], lilith["shots"], lilith["exact"], lilith["post_patch"]) == (False, 4, 4, 1)
    assert (lilith["lo"], lilith["hi"]) == (50, 50)
    assert lilith["proofs"][0].startswith("https://lens.sruon.dev/c/a#packet=")
    omega = got["Omega"]  # its MDB moved mid-fight: one value, and the range seen
    assert (omega["est"], omega["lo"], omega["hi"], omega["exact"]) == (20, 14, 20, 2)
    assert all(f["resist"] == 1.0 and f["s"] * (100 + f["mab"]) // 100 == 1560 for f in fits)


def test_one_resisted_shot_is_ambiguous_but_a_full_hit_beside_it_resolves():
    one = [*anchored(), shot(10, "Khimaira", 780)]  # 1560 / 2: MDB 0 at half, or 100 full
    got = by_mob(quickdraw.solve(one)[0])["Khimaira"]
    assert got["ambiguous"]
    both = [*anchored(), shot(10, "Khimaira", 780), shot(11, "Khimaira", 1560)]
    got = by_mob(quickdraw.solve(both)[0])["Khimaira"]
    assert (got["est"], got["ambiguous"], got["exact"]) == (0, False, 2)
    (half,) = [f for f in quickdraw.solve(both)[1] if f["damage"] == 780]
    assert (half["resist"], half["mdb"]) == (0.5, 0)


def test_calibration_slack_without_a_day_variant_is_not_ambiguity():
    # No day-boosted shot pins the calibration, so over a hundred survive. Every one that explains
    # Teodor's 1418 says MDB 10; the few that explain none of his shots say nothing against it.
    shots = [shot(n, mob, 1560) for n, mob in enumerate(("A", "B", "C", "A", "B", "C"))]
    shots += [shot(10, "Teodor", 1418), shot(11, "Teodor", 1418)]
    got = by_mob(quickdraw.solve(shots)[0])["Teodor"]
    assert (got["est"], got["ambiguous"], got["exact"]) == (10, False, 2)
    assert got["lo"] >= 8 and got["hi"] <= 12  # slack of a point or two widens the range, no more


def test_a_group_without_three_anchor_mobs_estimates_nothing():
    mdb, fits = quickdraw.solve([shot(0, "A", 1560), shot(1, "A", 1560), shot(2, "B", 1560)])
    assert mdb == [] and fits == []


def test_two_outfits_merge_on_the_same_mob():
    shots = anchored()
    shots += [shot(10, "Tenzen", 1300)]
    # A second shooter five years on, S=220 and MAB 17: 257 at MDB 0, 171 at Tenzen's 20... and one
    # unexplainable value, counted but fitting nothing.
    second = {"actor": 2, "outfit": 9, "cap": "b"}
    shots += [
        shot(100 + n, mob, 257, **second) for n, mob in enumerate(("X", "Y", "Z", "W", "X", "Y", "Z", "W"))
    ]
    shots += [shot(108, "W", 282, day=FIRE, **second)]  # floor(floor(220 * 1.1) * 117 / 100)
    shots += [shot(110, "Tenzen", 214, **second), shot(111, "Tenzen", 1, **second)]  # floor(25740 / 120)
    got = by_mob(quickdraw.solve(shots)[0])["Tenzen"]
    assert (got["est"], got["shots"], got["captures"], got["unexplained"]) == (20, 3, 2, 1)


def test_fill_writes_the_tables_and_leaves_out_flagged_buffed_and_strangers(con):
    put(con, "capture_trust", [{"capture_id": "f", "trust": "flagged", "at": 0}])
    base = {"client_version": "v", "message": 110, "action_id": 125, "recorder": True, "target_id": 5,
            "mab_buffs": []}  # fmt: skip
    ok = [
        {**base, **shot(i, m, d, day=day)}
        for i, (m, d, day) in enumerate(
            [
                ("A", 1560, NEUTRAL),
                ("B", 1560, NEUTRAL),
                ("C", 1560, NEUTRAL),
                ("A", 1560, NEUTRAL),
                ("B", 1560, NEUTRAL),
                ("C", 1560, NEUTRAL),
                ("G", 1560, NEUTRAL),
                ("G", 1714, FIRE),
                ("Tenzen", 1300, NEUTRAL),
                ("Tenzen", 1300, NEUTRAL),
            ]
        )
    ]
    out = [
        {**base, **shot(20, "Tenzen", 999, cap="f")},  # flagged capture
        {**base, **shot(21, "Tenzen", 999), "mab_buffs": [313]},  # under Wizard's Roll
        {**base, **shot(22, "Tenzen", 999), "recorder": False},  # a stranger's, gear unknown
        {**base, **shot(23, "Tenzen", 999), "gear_hash": None},
    ]  # before any gear packet
    put(con, "quickdraw_shots", ok + out)
    assert quickdraw.fill(con) == (5, 10)
    got = rows(con, "SELECT mob_name, est, shots, exact FROM quickdraw_mdb ORDER BY mob_name")
    assert got == [("A", 0, 2, 2), ("B", 0, 2, 2), ("C", 0, 2, 2), ("G", 0, 2, 2), ("Tenzen", 20, 2, 2)]
    fit = rows(con, "SELECT element, resist, mdb, exact FROM quickdraw_fits WHERE mob_name = 'Tenzen'")
    assert fit == [("fire", 1.0, 20, True)] * 2
    assert quickdraw.fill(con) == (5, 10)  # filling again swaps, not stacks
    assert rows(con, "SELECT count() FROM quickdraw_mdb") == [(5,)]
