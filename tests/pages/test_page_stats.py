"""A mob page's Estimated stats block (bestiary_stats): its mob_stats rows, and the captures wanted."""

from fill import ask, put


def test_the_block_reads_the_mobs_rows_and_wants(con):
    stat = {"zone_id": 77, "mob_name": "Raubahn", "level": 80, "captures": 1, "proofs": []}
    put(con, "mob_stats", [
        {**stat, "stat": "evasion", "method": "hit_rate_lc", "label": "statistical range", "est": 322,
         "lo": 318, "hi": 328, "n": 475, "bar": 500, "sufficient": False, "assumes": "BG"},
        {**stat, "stat": "agi", "method": "crit_rate", "label": "statistical range", "est": 69, "lo": 68,
         "hi": 70, "n": 3174, "bar": 500, "sufficient": True, "assumes": "BG"},
        {**stat, "mob_name": "Alexander", "stat": "agi", "method": "crit_rate", "label": "bound", "n": 1,
         "bar": 500, "sufficient": False, "assumes": "BG"},
    ])  # fmt: skip
    put(con, "mob_stats_wanted", [
        {"zone_id": 77, "mob_name": "Raubahn", "level": 80, "stat": "attack", "method": "melee",
         "kind": "research", "have": 0, "bar": 0, "capture": "Hits taken at levels 75, 78, and 80."},
    ])  # fmt: skip
    got = ask(con, "bestiary_stats", zone=77, name="Raubahn")
    assert [(r["kind"], r["stat"], r["method"], r["label"], r["est"], r["sufficient"]) for r in got] == [
        ("stat", "agi", "crit_rate", "statistical range", 69, True),
        ("stat", "evasion", "hit_rate_lc", "statistical range", 322, False),
        ("wanted", "attack", "melee", "research", None, False),
    ]
    assert got[2]["assumes"] == "Hits taken at levels 75, 78, and 80."


def test_the_wanted_list_puts_the_research_first_then_the_nearest(con):
    put(con, "captures", [{"capture_id": "a", "client_version": "v", "release": "r", "retail": True,
                           "packets": 0}])  # fmt: skip
    put(con, "names", [{"release": "r", "kind": "zone", "log_id": 0, "id": 77, "name": "Nyzul Isle"}])
    want = {"level": None, "bar": 500, "capture": "more swings"}
    put(con, "mob_stats_wanted", [
        {**want, "zone_id": 77, "mob_name": "Raubahn", "stat": "evasion", "method": "hit_rate_lc",
         "kind": "near_bar", "have": 475},
        {**want, "zone_id": 77, "mob_name": "Alexander", "stat": "agi", "method": "crit_rate",
         "kind": "near_bar", "have": 300},
        {**want, "zone_id": None, "mob_name": "", "stat": "agi", "method": "crit_rate", "kind": "research",
         "have": 0, "bar": 0, "capture": "dDEX 5, 8, 11, 14"},
    ])  # fmt: skip
    got = [(r["kind"], r["mob"], r["zone_name"]) for r in ask(con, "stats_wanted")]
    assert got == [
        ("research", "", None),
        ("near_bar", "Raubahn", "Nyzul Isle"),
        ("near_bar", "Alexander", "Nyzul Isle"),
    ]
