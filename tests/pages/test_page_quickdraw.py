"""A mob page's Quick Draw block (bestiary_quickdraw) and the mdb job sign (bestiary_jobs)."""

from fill import ask, put

ZONE = 0x0BE
MOB = 0x01000000 | (ZONE << 12) | 0x030
LENS = "https://lens.sruon.dev/c/"


def shot(cap, idx, action_id, message, **kw):
    return {"capture_id": cap, "idx": idx, "ts_ms": idx, "client_version": "v", "zone_id": ZONE,
            "mob_name": "Tenzen", "action_id": action_id, "message": message,
            "element": {131: "light", 132: "dark"}.get(action_id, "fire"), "mab_buffs": [], **kw}  # fmt: skip


def test_the_block_shows_the_estimate_sleeps_and_dispels(con):
    put(con, "captures", [{"capture_id": c, "client_version": "v", "release": "r", "retail": True,
                           "packets": 0} for c in "af"])  # fmt: skip
    put(con, "capture_trust", [{"capture_id": "f", "trust": "flagged", "at": 0}])
    put(
        con,
        "names",
        [
            {"release": "r", "kind": "status", "log_id": 0, "id": 2, "name": "Sleep"},
            {"release": "r", "kind": "status", "log_id": 0, "id": 93, "name": "Defense Boost"},
        ],
    )
    put(con, "quickdraw_mdb", [{"zone_id": ZONE, "mob_name": "Tenzen", "est": 20, "lo": 14, "hi": 20,
                                "shots": 5, "exact": 4, "unexplained": 1, "captures": 2, "post_patch": 1,
                                "ambiguous": False, "proofs": [LENS + "a#packet=10"]}])  # fmt: skip
    put(
        con,
        "quickdraw_shots",
        [
            shot("a", 10, 131, 141, status_id=2),  # Light Shot sleeps
            shot("a", 11, 131, 141, status_id=2),
            shot("a", 12, 131, 323),  # and has no effect once
            shot("a", 20, 132, 322, status_id=93),  # Dark Shot removes Defense Boost
            shot("a", 21, 132, 324),  # and misses one
            shot("f", 30, 131, 141, status_id=2),  # flagged capture, left out
        ],
    )
    got = ask(con, "bestiary_quickdraw", zone=ZONE, name="Tenzen")
    by = {r["kind"]: r for r in got}
    assert set(by) == {"mdb", "sleep", "sleep_none", "dispel", "dispel_none"}
    mdb = by["mdb"]
    assert (mdb["id"], mdb["lo"], mdb["hi"], mdb["n"], mdb["of"]) == (20, 14, 20, 4, 5)
    assert (mdb["captures"], mdb["ambiguous"], mdb["unexplained"], mdb["post_patch"]) == (2, False, 1, 1)
    assert mdb["proofs"] == [LENS + "a#packet=10"]
    assert (by["sleep"]["name"], by["sleep"]["n"], by["sleep"]["of"]) == ("Sleep", 2, 3)
    assert sorted(by["sleep"]["proofs"]) == [LENS + "a#packet=10", LENS + "a#packet=11"]
    assert (by["sleep_none"]["n"], by["sleep_none"]["of"]) == (1, 3)
    assert (by["dispel"]["id"], by["dispel"]["name"], by["dispel"]["n"], by["dispel"]["of"]) == (
        93,
        "Defense Boost",
        1,
        2,
    )
    assert (by["dispel_none"]["n"], by["dispel_none"]["of"]) == (1, 2)


def test_the_mdb_job_sign_names_the_trait_jobs_at_the_mobs_level(con):
    put(con, "captures", [{"capture_id": "a", "client_version": "v", "release": "r", "retail": True,
                           "packets": 0}])  # fmt: skip
    put(con, "bestiary_fights", [{"capture_id": "a", "zone_id": ZONE, "mob_id": MOB, "mob_name": "Tenzen",
                                  "name": "Tenzen", "model_id": 7, "level": 75, "idx": 1, "end_idx": 100,
                                  "fight_key": 1}])  # fmt: skip
    row = {"zone_id": ZONE, "mob_name": "Tenzen", "est": 16, "lo": 16, "hi": 16, "shots": 5, "exact": 4,
           "unexplained": 0, "captures": 2, "post_patch": 0, "ambiguous": False,
           "proofs": [LENS + "a#packet=10"]}  # fmt: skip
    put(con, "quickdraw_mdb", [row])
    got = [r for r in ask(con, "bestiary_jobs", zone=ZONE, name="Tenzen") if r["sign"] == "mdb"]
    # At level 75 the trait reads 16 on WHM (70) and RUN (70); RDM is still 12, BLU 10.
    assert [(r["id"], r["jobs"], r["n"], r["of"], r["proofs"]) for r in got] == [
        (16, ["RUN", "WHM"], 4, 5, [LENS + "a#packet=10"])
    ]


def test_no_mdb_sign_when_ambiguous_few_or_value_off_the_trait_ladder(con):
    put(con, "captures", [{"capture_id": "a", "client_version": "v", "release": "r", "retail": True,
                           "packets": 0}])  # fmt: skip
    put(con, "bestiary_fights", [{"capture_id": "a", "zone_id": ZONE, "mob_id": MOB,
                                  "mob_name": "Lady Lilith", "name": "Lady Lilith", "model_id": 7,
                                  "level": 99, "idx": 1, "end_idx": 100, "fight_key": 1}])  # fmt: skip
    row = {"zone_id": ZONE, "mob_name": "Lady Lilith", "est": 50, "lo": 50, "hi": 50, "shots": 5,
           "exact": 5, "unexplained": 0, "captures": 2, "post_patch": 0, "ambiguous": False,
           "proofs": []}  # fmt: skip
    put(con, "quickdraw_mdb", [row])
    got = [r for r in ask(con, "bestiary_jobs", zone=ZONE, name="Lady Lilith") if r["sign"] == "mdb"]
    assert [(r["id"], r["jobs"]) for r in got] == [(50, [])]  # no trait gives 50: native, so no jobs
    con.command("TRUNCATE TABLE quickdraw_mdb")
    put(con, "quickdraw_mdb", [{**row, "ambiguous": True}])
    assert [r for r in ask(con, "bestiary_jobs", zone=ZONE, name="Lady Lilith") if r["sign"] == "mdb"] == []
    con.command("TRUNCATE TABLE quickdraw_mdb")
    put(con, "quickdraw_mdb", [{**row, "exact": 1}])
    assert [r for r in ask(con, "bestiary_jobs", zone=ZONE, name="Lady Lilith") if r["sign"] == "mdb"] == []
