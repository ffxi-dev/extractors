"""magic_casts: each Blue Magic or elemental damage spell on a mob, with the recorder's stats then and
whether they stood, its outfit, the day and weather, and its watched Magic Atk. Bonus effects."""

from conftest import MOB, PLAYER, STRANGER, rows
from fill import put

from ffxi_extractors.index import run


def test_each_cast_with_the_recorders_stats(con):
    put(con, "captures", [{"capture_id": "a", "client_version": "v", "release": "r", "retail": True,
                           "packets": 0, "character_id": PLAYER}])  # fmt: skip
    put(
        con,
        "names",
        [{"release": "r", "kind": "spell_job", "log_id": 0, "id": 557, "name": "BLU", "log": "40"}],
    )
    put(con, "entity_changes", [{"capture_id": "a", "idx": 1, "ts_ms": 1000, "client_version": "v",
                                 "entity_id": MOB, "name": "Alexander", "monster": True}])  # fmt: skip
    put(con, "levels", [{"capture_id": "a", "idx": 1, "entity_id": MOB, "level": 80}])
    put(con, "character", [{"capture_id": "a", "idx": 4, "ts_ms": 4000, "client_version": "v",
                            "main_job": "BLU", "main_level": 99, "int": 80, "int_bonus": 15, "mnd": 70,
                            "mnd_bonus": 12, "chr": 70, "chr_bonus": 16}])  # fmt: skip
    # The outfit's first 0x050 is a change: the status update after it reflects it.
    put(con, "character_gear", [{"capture_id": "a", "idx": 3, "ts_ms": 3000, "client_version": "v",
                                 "character_id": PLAYER, "slot": "main", "item_id": 9,
                                 "item_index": 1}])  # fmt: skip
    put(
        con,
        "effects",
        [{"capture_id": "a", "idx": 20, "ts_ms": 20000, "client_version": "v", "status_id": 190}],
    )
    res = {"capture_id": "a", "client_version": "v", "target_id": MOB, "outcome": "landed", "zone_id": 77}
    put(con, "spell_results", [
        {**res, "idx": 10, "ts_ms": 10000, "caster_id": PLAYER, "spell_id": 557, "message": 2, "value": 148},
        {**res, "idx": 11, "ts_ms": 11000, "caster_id": PLAYER, "spell_id": 144, "message": 2, "value": 300},
        {**res, "idx": 12, "ts_ms": 12000, "caster_id": PLAYER, "spell_id": 1, "message": 7, "value": 50},
        {**res, "idx": 21, "ts_ms": 21000, "caster_id": PLAYER, "spell_id": 557, "message": 252,
         "value": 400},
        {**res, "idx": 22, "ts_ms": 22000, "caster_id": STRANGER, "spell_id": 557, "message": 2, "value": 99},
    ])  # fmt: skip
    run(con, None, "a", units={"magic_casts"})
    got = rows(con, "SELECT idx, mob_name, mob_level, kind, recorder, job_level, chr, stats_fresh,"
                    " outfit_ms, mab_buffs FROM magic_casts ORDER BY idx")  # fmt: skip
    assert got == [
        (10, "Alexander", 80, "blue_magic", True, 99, 86, True, 3000, []),
        (11, "Alexander", 80, "nuke", True, 99, 86, True, 3000, []),  # Fire (144): elemental magic
        (21, "Alexander", 80, "blue_magic", True, 99, 86, False, 3000, [190]),  # Magic Atk. Boost since
        (22, "Alexander", 80, "blue_magic", False, None, None, False, None, []),
    ]
