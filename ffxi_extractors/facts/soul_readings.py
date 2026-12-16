from ffxi_extractors.extract import ONE, Column, Derived, Table

# The Colosseum's counters read soul items back to their owner in two events, whose client bytecode (the
# zone 71 event DAT, decompiled) names each parameter. Trading a plate starts event 111: can it forge a
# reflector, the monster's level and family, the plate's feral skill and its FP cost. Trading a reflector
# starts event 112: the reflector's six exdata words verbatim (params 2 to 7), and in params 1 and 8 what
# only the server knows: the monster's main and support job, which skills it was born with, its family, and
# its FP used and capacity. The traded plate itself is the trade's (trades.event_idx), so its packed name
# ties the reading to the mob.

# A word of an event parameter: events keeps Int32s sign-extended.
W = "bitAnd(ifNull(params[{i}], 0), 4294967295)"
w = [W.format(i=i) for i in range(1, 9)]
# Event 112's feral skill stream: 7 entries of 19 bits, the first 5 bits the top of word 1, the rest words
# 2 to 5, as soul_reflectors reads the same bits from exdata bytes 8 to 23. ClickHouse evaluates both arms
# of the if for every k, so the unused arm's shift is clamped to 0 at k = 0 rather than reach -5.
REST = (
    f"toUInt128({w[3]}) + bitShiftLeft(toUInt128({w[4]}), 32)"
    f" + bitShiftLeft(toUInt128({w[5]}), 64) + bitShiftLeft(toUInt128({w[6]}), 96)"
)
ENTRY = (
    f"arrayMap(k -> toInt64(if(k = 0,"
    f" bitOr(bitShiftRight({w[2]}, 27), bitShiftLeft(bitAnd({REST}, 16383), 5)),"
    f" bitAnd(bitShiftRight({REST}, greatest(19 * k - 5, 0)), 524287))), range(7))"
)

SQL = f"""
SELECT e.capture_id AS capture_id, e.idx AS idx, e.ts_ms AS ts_ms, e.client_version AS client_version,
  'plate' AS kind, e.event_id AS event_id, e.npc_id AS npc_id, e.zone_id AS zone_id,
  sp.item_id AS item_id, sp.pool_id AS pool_id, sp.name AS name,
  toInt32(ifNull(e.params[2], 0)) AS level, toInt32(ifNull(e.params[3], 0)) AS family_id,
  toInt32(ifNull(e.params[4], 0)) AS skill_id, toInt32(ifNull(e.params[5], 0)) AS skill_level,
  toInt32(ifNull(e.params[6], 0)) AS fp,
  NULL AS main_job, NULL AS support_job, NULL AS born_with,
  NULL AS name_first, NULL AS name_second, NULL AS exp,
  NULL AS discipline, NULL AS temperament, NULL AS aggressiveness,
  NULL AS fp_used, NULL AS fp_capacity,
  emptyArrayInt64() AS skill_ids, emptyArrayInt64() AS skill_levels
FROM (SELECT * FROM events WHERE {ONE} AND zone_id = 71 AND event_id = 111 AND kind = 'start') e
LEFT JOIN (SELECT capture_id, idx, event_idx,
    toInt64(ifNull(tupleElement(
      arrayFirst(s -> tupleElement(s, 1) IN (2477, 2480, 2560), arrayZip(item_ids, slots)), 2), -1)) AS slot
  FROM trades WHERE {ONE} AND zone_id = 71) t
  ON t.capture_id = e.capture_id AND t.event_idx = e.idx
ASOF LEFT JOIN (SELECT capture_id, idx, toInt64(assumeNotNull(item_index)) AS slot, item_id, pool_id, name
  FROM soul_plates WHERE {ONE} AND container = 0) sp
  ON sp.capture_id = t.capture_id AND sp.slot = t.slot AND sp.idx <= t.idx
UNION ALL
SELECT capture_id, idx, ts_ms, client_version,
  'reflector' AS kind, event_id, npc_id, zone_id,
  toInt32(if(bitAnd({w[0]}, 15) = 1, 2500, 2478)) AS item_id,
  toInt32(bitAnd(bitShiftRight({w[1]}, 12), 65535)) AS pool_id, NULL AS name,
  toInt32(bitAnd(bitShiftRight({w[2]}, 20), 127)) AS level,
  toInt32(bitAnd({w[7]}, 255)) AS family_id,
  NULL AS skill_id, NULL AS skill_level, NULL AS fp,
  toInt32(bitAnd(bitShiftRight({w[0]}, 4), 31)) AS main_job,
  toInt32(bitAnd(bitShiftRight({w[0]}, 9), 31)) AS support_job,
  toInt32(bitAnd(bitShiftRight({w[0]}, 14), 127)) AS born_with,
  toInt32(bitAnd({w[1]}, 63)) AS name_first,
  toInt32(bitAnd(bitShiftRight({w[1]}, 6), 63)) AS name_second,
  toInt32(bitOr(bitAnd(bitShiftRight({w[1]}, 28), 15), bitShiftLeft(bitAnd({w[2]}, 15), 4))) AS exp,
  toInt32(bitAnd(bitShiftRight({w[2]}, 4), 255)) AS discipline,
  toInt32(bitAnd(bitShiftRight({w[2]}, 12), 15)) AS temperament,
  toInt32(bitAnd(bitShiftRight({w[2]}, 16), 15)) AS aggressiveness,
  toInt32(bitAnd(bitShiftRight({w[7]}, 18), 1023)) AS fp_used,
  toInt32(bitAnd(bitShiftRight({w[7]}, 8), 1023)) AS fp_capacity,
  arrayMap(v -> bitAnd(v, 4095), arrayFilter(v -> bitAnd(v, 4095) != 0, {ENTRY})) AS skill_ids,
  arrayMap(v -> bitAnd(bitShiftRight(v, 12), 127),
    arrayFilter(v -> bitAnd(v, 4095) != 0, {ENTRY})) AS skill_levels
FROM events WHERE {ONE} AND zone_id = 71 AND event_id = 112 AND kind = 'start'
"""


class SoulReadings(Derived):
    name = "soul_readings"
    version = 2
    doc = "Each soul plate or reflector a Colosseum counter read back to the character, decoded."
    reads = frozenset({"events", "trades", "souls"})
    order = "kind, idx"
    sql = SQL
    tables = (
        Table(
            "soul_readings",
            "One row per soul item a Pankration counter in The Colosseum (zone 71) read back to the"
            " character: a traded plate's appraisal (event 111, kind plate) or a traded reflector's data"
            " confirmation (event 112, kind reflector). The client's own event bytecode names each"
            " parameter; event 112's params 2 to 7 are the reflector's exdata words verbatim, and its"
            " params 1 and 8 add what only the NPC says: the monster's main and support job, the skills it"
            " was born with, its family, and its FP.",
            (
                Column("kind", None, "plate (event 111) or reflector (event 112)."),
                Column("event_id", None, "The event: 111 or 112."),
                Column("npc_id", None, "The counter NPC."),
                Column("zone_id", None, "71, The Colosseum."),
                Column("item_id", None, "The plate traded, from its soul_plates row; or 2478 or 2500."),
                Column("pool_id", None, "The monster kind's id: the traded plate's, or the readout's."),
                Column("name", None, "The traded plate's packed monster name, for a plate reading."),
                Column("level", None, "The monster's level the counter reads out."),
                Column("family_id", None, "Its family: family_names names it (67 mandragora)."),
                Column("skill_id", None, "A plate's feral skill: pankration_names names it."),
                Column("skill_level", None, "That skill's level."),
                Column("fp", None, "The skill's FP cost, as the counter quotes it."),
                Column("main_job", None, "The monster's main job, 1 Warrior to 18 Puppetmaster; 0 none."),
                Column("support_job", None, "Its support job, numbered the same; 0 none."),
                Column("born_with", None, "Bits 0 to 6: which of its skills it was born with."),
                Column("name_first", None, "The pet name's first word, as soul_reflectors."),
                Column("name_second", None, "Its second word."),
                Column("exp", None, "Experience into the level, of the 200 a level takes."),
                Column("discipline", None, "Accumulated discipline, 0 to 127: shown over 16."),
                Column("temperament", None, "Accumulated temperament, 0 to 15: shown over 2."),
                Column("aggressiveness", None, "Accumulated aggressiveness, 0 to 15: shown over 2."),
                Column("fp_used", None, "FP its skills take now."),
                Column("fp_capacity", None, "FP it can hold."),
                Column("skill_ids", None, "Its feral skills: pankration_names names them."),
                Column("skill_levels", None, "Each skill's level, in skill_ids' order."),
            ),
        ),
    )
