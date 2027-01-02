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
