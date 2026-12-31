"""quickdraw_shots: each Quick Draw result, with the recorder's gear, weather, day, and watched buffs at
the shot, for quickdraw.fill's Magic Defense Bonus estimate."""

from conftest import MOB, PLAYER, STRANGER, rows
from fill import put

from ffxi_extractors.index import run

ZONE = 0x0BE
# 2025-07-26 06:20:00 UTC starts a Firesday (day 0): (ts / 1000 - 1009810800) * 25 / 86400 is a whole
# multiple of 8. Each Vana'diel day lasts 3456 s.
FIRESDAY_MS = 1753542000000
DAY_MS = 3456000


def shot(idx, ts, action_id, message, value, actor=PLAYER):
    return [
        {"capture_id": "a", "idx": idx, "ts_ms": ts, "client_version": "v", "category": 6,
         "action_id": action_id, "actor_id": actor, "target_id": MOB, "message": message,
         "value": value},
    ]  # fmt: skip


def test_each_shot_with_the_recorders_context(con):
    put(con, "captures", [{"capture_id": "a", "client_version": "v", "release": "r", "retail": True,
                           "packets": 0, "character_id": PLAYER}])  # fmt: skip
    put(con, "entity_changes", [{"capture_id": "a", "idx": 1, "ts_ms": FIRESDAY_MS, "client_version": "v",
                                 "entity_id": MOB, "name": "Khimaira", "monster": True}])  # fmt: skip
    gear = {"capture_id": "a", "client_version": "v", "character_id": PLAYER, "item_index": 1}
    put(con, "character_gear", [
        {**gear, "idx": 2, "ts_ms": FIRESDAY_MS, "slot": "range", "item_id": 20842},
        {**gear, "idx": 3, "ts_ms": FIRESDAY_MS, "slot": "ammo", "item_id": 17320},
        {**gear, "idx": 4, "ts_ms": FIRESDAY_MS, "slot": "main", "item_id": 20695},
        {**gear, "idx": 5, "ts_ms": FIRESDAY_MS, "slot": "sub", "item_id": 20596},
    ])  # fmt: skip
    put(con, "weather", [
        {"capture_id": "a", "idx": 6, "ts_ms": FIRESDAY_MS, "client_version": "v", "zone_id": ZONE,
         "weather_id": 4},
        {"capture_id": "a", "idx": 15, "ts_ms": FIRESDAY_MS + DAY_MS, "client_version": "v",
         "zone_id": ZONE, "weather_id": 0},
    ])  # fmt: skip
    # A watched Magic Atk. Bonus effect over the first shot only, and one never watched (Haste).
    put(con, "effects", [
        {"capture_id": "a", "idx": 7, "ts_ms": FIRESDAY_MS, "client_version": "v", "status_id": 313,
         "ended_ms": FIRESDAY_MS + 60000},
        {"capture_id": "a", "idx": 8, "ts_ms": FIRESDAY_MS, "client_version": "v", "status_id": 33},
    ])  # fmt: skip
    acts = [{"capture_id": "a", "idx": i, "ts_ms": t, "client_version": "v", "category": 6,
             "actor_id": a, "zone_id": ZONE, "resend": re}
            for i, t, a, re in ((10, FIRESDAY_MS + 1000, PLAYER, False),
                                (11, FIRESDAY_MS + 1200, PLAYER, True),
                                (20, FIRESDAY_MS + DAY_MS + 1000, PLAYER, False),
                                (21, FIRESDAY_MS + DAY_MS + 2000, PLAYER, False),
                                (22, FIRESDAY_MS + DAY_MS + 3000, PLAYER, False),
                                (23, FIRESDAY_MS + DAY_MS + 4000, STRANGER, False))]  # fmt: skip
    put(con, "actions", acts)
    put(con, "action_results", [
        *shot(10, FIRESDAY_MS + 1000, 125, 110, 1714),  # Fire Shot, buffed, fire weather, Firesday
        *shot(11, FIRESDAY_MS + 1200, 125, 110, 1714),  # its resend, skipped
        *shot(20, FIRESDAY_MS + DAY_MS + 1000, 130, 110, 1560),  # Water Shot, next day, buff ended
        *shot(21, FIRESDAY_MS + DAY_MS + 2000, 131, 141, 2),  # Light Shot sleeps
        *shot(22, FIRESDAY_MS + DAY_MS + 3000, 132, 322, 43),  # Dark Shot dispels
        *shot(23, FIRESDAY_MS + DAY_MS + 4000, 126, 110, 500, actor=STRANGER),
    ])  # fmt: skip
    run(con, None, "a", units={"quickdraw_shots"})
    got = rows(con, "SELECT idx, element, message, damage, status_id, recorder, vana_day,"
                    " weather_id, gun_id, ammo_id, main_id, sub_id, mab_buffs"
                    " FROM quickdraw_shots ORDER BY idx")  # fmt: skip
    assert got == [
        (10, "fire", 110, 1714, None, True, 0, 4, 20842, 17320, 20695, 20596, [313]),
        (20, "water", 110, 1560, None, True, 1, 0, 20842, 17320, 20695, 20596, []),
        (21, "light", 141, None, 2, True, 1, 0, 20842, 17320, 20695, 20596, []),
        (22, "dark", 322, None, 43, True, 1, 0, 20842, 17320, 20695, 20596, []),
        (
            23,
            "ice",
            110,
            500,
            None,
            False,
            1,
            0,
            None,
            None,
            None,
            None,
            [],
        ),  # the zone's weather is anyone's
    ]
    names = rows(con, "SELECT DISTINCT mob_name, zone_id FROM quickdraw_shots")
    assert names == [("Khimaira", ZONE)]


def test_gear_is_the_last_worn_and_an_emptied_slot_reads_0(con):
    put(con, "captures", [{"capture_id": "a", "client_version": "v", "release": "r", "retail": True,
                           "packets": 0, "character_id": PLAYER}])  # fmt: skip
    gear = {"capture_id": "a", "client_version": "v", "character_id": PLAYER, "item_index": 1}
    put(con, "character_gear", [
        {**gear, "idx": 1, "ts_ms": 1000, "slot": "range", "item_id": 20842},
        {**gear, "idx": 2, "ts_ms": 1000, "slot": "ammo", "item_id": 17320},
        {**gear, "idx": 11, "ts_ms": 5000, "slot": "ammo", "item_id": 21327},  # between the shots
        {**gear, "idx": 12, "ts_ms": 5000, "slot": "range", "item_id": 0, "item_index": 0},  # emptied
    ])  # fmt: skip
    put(con, "actions", [{"capture_id": "a", "idx": i, "ts_ms": t, "client_version": "v", "category": 6,
                          "actor_id": PLAYER, "zone_id": ZONE, "resend": False}
                         for i, t in ((10, 2000), (20, 6000))])  # fmt: skip
    put(con, "action_results", [*shot(10, 2000, 125, 110, 100), *shot(20, 6000, 125, 110, 100)])
    run(con, None, "a", units={"quickdraw_shots"})
    got = rows(con, "SELECT idx, gun_id, ammo_id FROM quickdraw_shots ORDER BY idx")
    assert got == [(10, 20842, 17320), (20, 0, 21327)]
    hashes = rows(con, "SELECT DISTINCT gear_hash FROM quickdraw_shots")
    assert len(hashes) == 2  # the outfit changed, so quickdraw.fill calibrates each separately
