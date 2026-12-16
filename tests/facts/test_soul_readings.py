"""The Colosseum counters' soul readouts decoded from their events, the plate appraisal tied to the traded
plate. The parameters are real: 5yyINe8UOSSg packet 65751 (event 112) and -72EJ_gHDDxm's event 111."""

from conftest import rows
from fill import put

from ffxi_extractors.index import run

# Event 112's start parameters for a pool 514, level 6 reflector: the six exdata words in params 2 to 7,
# the jobs in params 1 and 8 (5yyINe8UOSSg packet 65751).
READOUT = [1557104, 2105344, 7229440, 0, 0, 201326592, 391, 16129]
# Event 111's: a plate the counter can forge from, a level 1 family 6 monster with skill 171 at 17 FP.
APPRAISAL = [153782, 1, 6, 171, 0, 17, 0, 0]


def event(idx, event_id, params, capture="h"):
    return {"capture_id": capture, "idx": idx, "ts_ms": idx * 1000, "kind": "start", "zone_id": 71,
            "event_id": event_id, "npc_id": 17068551, "params": params}  # fmt: skip


def test_a_reflector_readout_decodes_the_exdata_words_and_the_jobs(con):
    put(con, "events", [event(10, 112, READOUT)])
    run(con, None, "h", units={"soul_readings"})
    got = rows(
        con,
        "SELECT kind, item_id, pool_id, level, main_job, support_job, born_with, exp,"
        " discipline, temperament, aggressiveness, fp_used, fp_capacity, family_id,"
        " skill_ids, skill_levels FROM soul_readings",
    )
    assert got == [("reflector", 2478, 514, 6, 7, 1, 95, 0, 0, 5, 14, 0, 63, 1, [451], [6])]


def test_a_plate_appraisal_reads_the_traded_plate(con):
    put(con, "events", [event(20, 111, APPRAISAL)])
    put(con, "trades", [{"capture_id": "h", "idx": 18, "zone_id": 71, "npc_id": 17068551,
                         "item_ids": [2477], "slots": [30], "event_idx": 20}])  # fmt: skip
    put(con, "soul_plates", [
        {"capture_id": "h", "idx": 5, "ts_ms": 5000, "container": 0, "item_index": 30, "item_id": 2477,
         "name": "TinyMandragora", "pool_id": 193, "level": 1, "skill_id": 171, "fp": 17, "quality": 7},
        {"capture_id": "h", "idx": 25, "ts_ms": 25000, "container": 0, "item_index": 30, "item_id": 2477,
         "name": "Later", "pool_id": 9, "level": 9, "skill_id": 9, "fp": 9, "quality": 9},  # after the trade
    ])  # fmt: skip
    run(con, None, "h", units={"soul_readings"})
    got = rows(con, "SELECT kind, item_id, pool_id, name, level, family_id, skill_id, fp FROM soul_readings")
    assert got == [("plate", 2477, 193, "TinyMandragora", 1, 6, 171, 17)], "the slot's plate as of the trade"
