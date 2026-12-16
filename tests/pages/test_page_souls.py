"""A mob page's Soul Plates: the plates trapped on camera or matching the mob's packed name, the reflectors
their pools tie to it, the counters' readouts, and the Pankration names the parts use."""

from fill import ask, put

ZONE = 116
MOB = 0x01000000 | (ZONE << 12) | 0x012


def fill(con):
    put(con, "captures", [
        {"capture_id": c, "client_version": "v", "release": r, "retail": True, "packets": 0}
        for c, r in (("a", "r1"), ("b", "r2"), ("f", "r2"))])  # fmt: skip
    put(con, "capture_trust", [{"capture_id": "f", "trust": "flagged", "at": 0}])
    plate = {"container": 0, "item_index": 53, "item_id": 2477, "name": "TinyMandragora", "pool_id": 193,
             "level": 1, "skill_id": 455, "fp": 8, "quality": 7}  # fmt: skip
    put(con, "soul_plates", [
        # Trapped on camera: the strongest tie, its Lens link the trapper's hit. The world names the mob
        # without the bestiary's spaces, so the tie packs both sides.
        {**plate, "capture_id": "a", "idx": 1042, "ts_ms": 1, "trap_idx": 1034, "mob_id": MOB,
         "mob_name": "TinyMandragora", "zone_id": ZONE},
        # Trapped with no update naming the mob: the packed name and the hit's zone still tie it.
        {**plate, "capture_id": "b", "idx": 6, "ts_ms": 2, "trap_idx": 5, "mob_id": MOB, "zone_id": ZONE},
        # The same plate listed in another capture: a name match only.
        {**plate, "capture_id": "b", "idx": 7, "ts_ms": 2},
        # Another name: not this mob's.
        {**plate, "capture_id": "b", "idx": 8, "ts_ms": 3, "name": "WildRabbit", "pool_id": 9},
        # Flagged: left out.
        {**plate, "capture_id": "f", "idx": 9, "ts_ms": 4},
        # Another mob, tied only by its trapper's hit, the world naming it without the page's space.
        {**plate, "capture_id": "a", "idx": 60, "ts_ms": 5, "trap_idx": 58, "mob_id": MOB + 1,
         "mob_name": "HerculesBeetle", "zone_id": 2, "name": "HerculesBeetle", "pool_id": 228},
    ])  # fmt: skip
    reflector = {"container": 0, "item_index": 76, "name_first": 4, "name_second": 16, "pool_id": 193,
                 "exp": 0, "discipline": 0, "temperament": 14, "aggressiveness": 10}  # fmt: skip
    put(con, "soul_reflectors", [
        {**reflector, "capture_id": "a", "idx": 14618, "ts_ms": 5, "item_id": 2478, "level": 1,
         "skill_ids": [221], "skill_levels": [1]},
        # The same pet later, leveled: one row, the newest state.
        {**reflector, "capture_id": "b", "idx": 20, "ts_ms": 6, "item_id": 2500, "level": 3,
         "skill_ids": [221, 451], "skill_levels": [2, 6]},
        # Another pool: not this mob's.
        {**reflector, "capture_id": "b", "idx": 21, "ts_ms": 7, "item_id": 2478, "pool_id": 9, "level": 1,
         "skill_ids": [], "skill_levels": []},
    ])  # fmt: skip
    put(con, "soul_readings", [
        {"capture_id": "b", "idx": 30, "ts_ms": 8, "kind": "reflector", "event_id": 112,
         "npc_id": 17068551, "zone_id": 71, "item_id": 2478, "pool_id": 193, "level": 3, "family_id": 67,
         "main_job": 7, "support_job": 1, "born_with": 0, "name_first": 4, "name_second": 16, "exp": 10,
         "discipline": 0, "temperament": 14, "aggressiveness": 10, "fp_used": 12, "fp_capacity": 63,
         "skill_ids": [221, 451], "skill_levels": [2, 6]},
        {"capture_id": "b", "idx": 40, "ts_ms": 9, "kind": "plate", "event_id": 111,
         "npc_id": 17068551, "zone_id": 71, "item_id": 2477, "pool_id": 193, "name": "TinyMandragora",
         "level": 1, "family_id": 67, "skill_id": 455, "skill_level": 0, "fp": 8},
    ])  # fmt: skip
    put(con, "names", [
        {"release": r, "kind": "pankration", "log_id": 0, "id": i, "name": n}
        for r in ("r1", "r2")
        for i, n in ((455, "Beast Killer"), (221, "Defense Bonus"), (451, "Undead Killer"),
                     (7, "Main Job: Paladin"), (31, "Support Job: Warrior"))
    ] + [{"release": "r2", "kind": "family", "log_id": 0, "id": 67, "name": "mandragora"}])  # fmt: skip


def test_the_mob_page_ties_plates_reflectors_and_readouts_to_the_mob(con):
    fill(con)
    rows = ask(con, "bestiary_souls", zone=ZONE, name="Tiny Mandragora")
    parts = {r["part"]: r for r in rows}
    plates = [r for r in rows if r["part"] == "plate"]
    assert len(plates) == 1 and plates[0]["n"] == 2, "trapped and name-matched, the flagged one out"
    assert plates[0]["trapped"] == 1 and plates[0]["lens_url"].endswith("/c/b#packet=5"), (
        "the Lens link opens the newest trapper's hit"
    )
    assert (plates[0]["plate_name"], plates[0]["skill_id"], plates[0]["fp"]) == ("TinyMandragora", 455, 8)
    reflectors = [r for r in rows if r["part"] == "reflector"]
    assert len(reflectors) == 1, "one pet: pool and name words, its newest state"
    assert (reflectors[0]["level"], reflectors[0]["skill_ids"], reflectors[0]["item_id"]) == (
        3, [221, 451], 2500)  # fmt: skip
    assert parts["reading"]["main_job"] == 7 and parts["reading"]["support_job"] == 1
    assert parts["reading"]["family_id"] == 67 and parts["reading"]["fp_capacity"] == 63
    assert parts["reading_plate"]["skill_id"] == 455 and parts["reading_plate"]["level"] == 1
    names = {(r["kind"], r["id"]): r["label"] for r in rows if r["part"] == "name"}
    assert names[("pankration", 455)] == "Beast Killer" and names[("family", 67)] == "mandragora"
    assert ("pankration", 7) in names and ("pankration", 31) in names, "the jobs' words"
    assert ("pankration", 9) not in names


def test_a_trapped_mob_the_world_names_without_the_pages_space_is_still_trapped(con):
    fill(con)
    rows = ask(con, "bestiary_souls", zone=2, name="Hercules Beetle")
    plates = [r for r in rows if r["part"] == "plate"]
    assert len(plates) == 1 and plates[0]["trapped"] == 1
    assert plates[0]["lens_url"].endswith("/c/a#packet=58"), "the Lens link opens the trapper's hit"


def test_a_mob_with_no_plate_shows_nothing(con):
    fill(con)
    assert ask(con, "bestiary_souls", zone=ZONE, name="Carrion Crow") == []
