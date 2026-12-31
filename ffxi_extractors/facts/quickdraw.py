from ffxi_extractors.extract import MATERIALIZE, NAMES, ONE, Column, Derived, Table

# Quick Draw shots come as category 6 actions, their ids the ability's less 512: 125 Fire Shot, 126 Ice,
# 127 Wind, 128 Earth, 129 Thunder, 130 Water, 131 Light, 132 Dark. The messages: 110 deals damage, 141
# lands an effect (Light Shot's sleep, value the status), 322 removes one (Dark Shot's dispel, value the
# status), 323 and 324 no effect.
SHOTS = (125, 126, 127, 128, 129, 130, 131, 132)
MESSAGES = (110, 141, 322, 323, 324)
ELEMENTS = ("fire", "ice", "wind", "earth", "thunder", "water", "light", "dark")
# Effects on the recorder that change Magic Atk. Bonus by an amount no packet carries, so quickdraw.fill
# leaves shots under them out: Magic Atk. Boost (190), Wizard's Roll (313), Vorseal (602), Colure
# Active (612), ids as the client's status list (client decode).
WATCHED = (190, 313, 602, 612)

SQL = f"""
WITH
s AS MATERIALIZED (
  SELECT r.capture_id AS capture_id, r.idx AS idx, r.ts_ms AS ts_ms, r.client_version AS client_version,
    r.actor_id AS actor_id, r.target_id AS target_id, a.zone_id AS zone_id,
    r.action_id AS action_id, r.message AS message, r.value AS value
  FROM (SELECT * FROM action_results WHERE {ONE} AND category = 6 AND action_id IN {SHOTS}
    AND message IN {MESSAGES}) r
  JOIN (SELECT capture_id, idx, zone_id FROM actions WHERE {ONE} AND category = 6 AND NOT resend) a
    ON a.capture_id = r.capture_id AND a.idx = r.idx),
g AS (SELECT capture_id, idx,
    anyIf(item_id, slot = 'range') AS gun_id, anyIf(item_id, slot = 'ammo') AS ammo_id,
    anyIf(item_id, slot = 'main') AS main_id, anyIf(item_id, slot = 'sub') AS sub_id,
    cityHash64(arrayStringConcat(arrayMap(t -> concat(t.1, '=', toString(t.2)),
      arraySort(t -> t.1, groupArray((slot, item_id)))), ',')) AS gear_hash
  FROM (SELECT s.capture_id AS capture_id, s.idx AS idx, w.slot AS slot,
      argMax(if(w.item_index = 0, 0, w.item_id), w.idx) AS item_id
    FROM (SELECT capture_id, idx, slot, item_id, item_index FROM character_gear WHERE {ONE}
      AND capture_id IN (SELECT capture_id FROM s)) w
    JOIN s ON s.capture_id = w.capture_id WHERE w.idx <= s.idx GROUP BY s.capture_id, s.idx, w.slot)
  GROUP BY capture_id, idx),
w AS (SELECT s.capture_id AS capture_id, s.idx AS idx, argMax(e.weather_id, e.idx) AS weather_id
  FROM (SELECT capture_id, idx, weather_id FROM weather WHERE {ONE}
    AND capture_id IN (SELECT capture_id FROM s)) e
  JOIN s ON s.capture_id = e.capture_id WHERE e.idx <= s.idx GROUP BY s.capture_id, s.idx),
b AS (SELECT s.capture_id AS capture_id, s.idx AS idx, arraySort(groupUniqArray(e.status_id)) AS mab_buffs
  FROM (SELECT capture_id, ts_ms, ended_ms, status_id FROM effects WHERE {ONE}
    AND status_id IN {WATCHED} AND capture_id IN (SELECT capture_id FROM s)) e
  JOIN s ON s.capture_id = e.capture_id
  WHERE e.ts_ms <= s.ts_ms AND (e.ended_ms IS NULL OR e.ended_ms > s.ts_ms)
  GROUP BY s.capture_id, s.idx)
SELECT s.capture_id AS capture_id, s.idx AS idx, s.ts_ms AS ts_ms, s.client_version AS client_version,
  s.actor_id AS actor_id, s.target_id AS target_id, n.entity_name AS mob_name, s.zone_id AS zone_id,
  {list(ELEMENTS)}[s.action_id - 124] AS element, s.action_id AS action_id, s.message AS message,
  if(s.message = 110, s.value, NULL) AS damage,
  if(s.message IN (141, 322), toInt32(s.value), NULL) AS status_id,
  s.actor_id = coalesce(c.character_id, 0) AS recorder,
  toInt32(intDiv((intDiv(s.ts_ms, 1000) - 1009810800) * 25, 86400) % 8) AS vana_day,
  w.weather_id AS weather_id,
  if(recorder, g.gun_id, NULL) AS gun_id, if(recorder, g.ammo_id, NULL) AS ammo_id,
  if(recorder, g.main_id, NULL) AS main_id, if(recorder, g.sub_id, NULL) AS sub_id,
  if(recorder, g.gear_hash, NULL) AS gear_hash,
  if(recorder, coalesce(b.mab_buffs, []), []) AS mab_buffs
FROM s
JOIN (SELECT capture_id, character_id FROM captures WHERE {ONE}) c ON c.capture_id = s.capture_id
LEFT JOIN g ON g.capture_id = s.capture_id AND g.idx = s.idx
LEFT JOIN w ON w.capture_id = s.capture_id AND w.idx = s.idx
LEFT JOIN b ON b.capture_id = s.capture_id AND b.idx = s.idx
ASOF LEFT JOIN {NAMES} n ON n.capture_id = s.capture_id AND n.entity_id = s.target_id AND n.idx <= s.idx
{MATERIALIZE}
"""


class QuickdrawShots(Derived):
    name = "quickdraw_shots"
    version = 1
    doc = "Each Quick Draw shot, by anyone in view, with the recorder's context for quickdraw.fill."
    reads = frozenset({"decode", "actions", "entity_changes", "character", "weather", "effects"})
    order = "zone_id, mob_name, ts_ms"  # a mob page reads its mob's rows
    sql = SQL
    tables = (
        Table(
            "quickdraw_shots",
            "One row per Quick Draw result (action_results, category 6, resends skipped), by anyone in"
            " view. The gear, weather, day, and buff columns are the recorder's state at the shot, for"
            " quickdraw.fill's Magic Defense Bonus estimate; they are NULL or empty on other players'"
            " shots.",
            (
                Column("actor_id", None, "Who shot."),
                Column("target_id", None, "The mob."),
                Column("mob_name", None, "The mob's name as the client spells it, as the bestiary's."),
                Column("zone_id", None, "The zone."),
                Column(
                    "element",
                    None,
                    "The shot's element: fire, ice, wind, earth, thunder, water, light, or dark.",
                ),
                Column("action_id", None, "The shot as the packet sends it: its ability id less 512."),
                Column(
                    "message",
                    None,
                    "The result's message: 110 damage, 141 slept, 322 dispelled, 323 or 324 no effect.",
                ),
                Column("damage", None, "The damage dealt (message 110)."),
                Column("status_id", None, "The status landed (141) or removed (322)."),
                Column("recorder", None, "Whether the recording character shot."),
                Column(
                    "vana_day",
                    None,
                    "The Vana'diel day from the packet's time: 0 Firesday to 7"
                    " Darksday, in element order fire, earth, water, wind, ice,"
                    " thunder, light, dark.",
                ),
                Column("weather_id", None, "The zone's weather at the shot, as weather sends it."),
                Column("gun_id", None, "The recorder's ranged weapon then; 0 an empty slot."),
                Column("ammo_id", None, "The recorder's ammo then."),
                Column("main_id", None, "The recorder's main weapon then, whose Magic Damage counts."),
                Column("sub_id", None, "The recorder's sub weapon then, whose Magic Damage counts too."),
                Column(
                    "gear_hash",
                    None,
                    "A hash of every slot the recorder wore then: quickdraw.fill"
                    " calibrates within one outfit.",
                ),
                Column(
                    "mab_buffs",
                    None,
                    "The recorder's active effects among the watched Magic Atk."
                    " Bonus ones (190, 313, 602, 612): shots under any are left"
                    " out of the estimate.",
                ),
            ),
        ),
    )
