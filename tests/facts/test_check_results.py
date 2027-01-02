"""check_results: each /check reply with the recorder's accuracy and attack then, whether each reading
still stood, and the evasion and defense bounds the reply sets."""

from conftest import MOB, PLAYER, rows
from fill import put

from ffxi_extractors.index import run


def test_bounds_from_fresh_readings_only(con):
    put(con, "captures", [{"capture_id": "a", "client_version": "v", "release": "r", "retail": True,
                           "packets": 0, "character_id": PLAYER}])  # fmt: skip
    put(con, "entity_changes", [{"capture_id": "a", "idx": 1, "ts_ms": 1000, "client_version": "v",
                                 "entity_id": MOB, "name": "Fomor Beastmaster",
                                 "monster": True}])  # fmt: skip
    gear = {"capture_id": "a", "client_version": "v", "character_id": PLAYER, "item_index": 1,
            "slot": "ring1"}  # fmt: skip
    put(con, "character_gear", [
        {**gear, "idx": 2, "ts_ms": 2000, "item_id": 100},
        {**gear, "idx": 30, "ts_ms": 30000, "item_id": 100},  # a zone-in's copy: no change
        {**gear, "idx": 50, "ts_ms": 50000, "item_id": 101},  # a swap
    ])  # fmt: skip
    put(con, "character", [{"capture_id": "a", "idx": 3, "ts_ms": 3000, "client_version": "v",
                            "character_id": PLAYER, "main_level": 80, "attack": 400}])  # fmt: skip
    put(con, "character_params", [{"capture_id": "a", "idx": 4, "ts_ms": 4000, "client_version": "v",
                                   "character_id": PLAYER, "kind": "main", "accuracy": 286,
                                   "attack": 400}])  # fmt: skip
    # Haste renewed at 20 s: its first application ends then, which changes nothing. Protect lands at 60 s.
    eff = {"capture_id": "a", "client_version": "v"}
    put(con, "effects", [
        {**eff, "idx": 5, "ts_ms": 2500, "status_id": 33, "ended_ms": 20000},
        {**eff, "idx": 20, "ts_ms": 20000, "status_id": 33, "renewed": True},
        {**eff, "idx": 60, "ts_ms": 60000, "status_id": 40},
    ])  # fmt: skip
    chk = {"capture_id": "a", "client_version": "v", "target_id": MOB, "level": 80, "word": 68, "zone_id": 25}
    put(con, "checks", [
        {**chk, "idx": 10, "ts_ms": 10000, "message": 174, "evasion": "neutral", "defense": "neutral"},
        {**chk, "idx": 40, "ts_ms": 40000, "message": 177, "evasion": "low", "defense": "neutral"},
        {**chk, "idx": 55, "ts_ms": 55000, "message": 171, "evasion": "high", "defense": "neutral"},
    ])  # fmt: skip
    run(con, None, "a", units={"check_results"})
    got = rows(con, "SELECT idx, mob_name, accuracy, accuracy_fresh, attack_fresh, evasion_lo, evasion_hi,"
                    " defense_lo, defense_hi FROM check_results ORDER BY idx")  # fmt: skip
    assert got == [
        (10, "Fomor Beastmaster", 286, True, True, 277, 316, 320, 400),  # neutral: 286 - 9 to 286 + 30
        (40, "Fomor Beastmaster", 286, True, True, None, 276, 320, 400),  # low: EVA <= 286 - 10
        (55, "Fomor Beastmaster", 286, False, False, None, None, None, None),  # the swap at 50 s came between
    ]


def test_an_inert_effect_leaves_a_reading_standing(con):
    put(con, "captures", [{"capture_id": "a", "client_version": "v", "release": "r", "retail": True,
                           "packets": 0, "character_id": PLAYER}])  # fmt: skip
    put(con, "character_params", [{"capture_id": "a", "idx": 4, "ts_ms": 4000, "client_version": "v",
                                   "character_id": PLAYER, "kind": "main", "accuracy": 300}])  # fmt: skip
    # Haste lands and Copy Image wears after the reading: neither moves accuracy. Dia lowers defense:
    # it does.
    put(con, "effects", [
        {"capture_id": "a", "idx": 5, "ts_ms": 5000, "client_version": "v", "status_id": 33},
        {"capture_id": "a", "idx": 6, "ts_ms": 5000, "client_version": "v", "status_id": 66,
         "ended_ms": 6000},
        {"capture_id": "a", "idx": 20, "ts_ms": 20000, "client_version": "v", "status_id": 134},
    ])  # fmt: skip
    chk = {"capture_id": "a", "client_version": "v", "target_id": MOB, "level": 80, "word": 68,
           "message": 177, "evasion": "low", "defense": "neutral"}  # fmt: skip
    put(con, "checks", [{**chk, "idx": 10, "ts_ms": 10000}, {**chk, "idx": 30, "ts_ms": 30000}])
    run(con, None, "a", units={"check_results"})
    got = rows(con, "SELECT idx, accuracy_fresh, evasion_hi FROM check_results ORDER BY idx")
    assert got == [(10, True, 290), (30, False, None)]
