from ffxi_extractors.extract import MATERIALIZE, NAMES, ONE, Column, Derived, Table
from ffxi_extractors.facts.freshness import CHANGES, fresh
from ffxi_extractors.facts.quickdraw import WATCHED

# Damage spells on mobs whose damage reads the caster's and target's stats: Blue Magic (the spells
# retail-resources' spell jobs give BLU) and elemental magic (spell_elemental, setup.sql). Messages 2 and
# 252 (a magic burst) deal damage; 264 is an area spell's damage on a further target.
SQL = f"""
WITH
s AS MATERIALIZED (
  SELECT r.capture_id AS capture_id, r.idx AS idx, r.ts_ms AS ts_ms, r.client_version AS client_version,
    r.caster_id AS actor_id, r.target_id AS target_id, r.zone_id AS zone_id, r.spell_id AS spell_id,
    r.message AS message, r.value AS value, c.character_id AS me, c.release AS release
  FROM (SELECT * FROM spell_results WHERE {ONE} AND message IN (2, 252, 264) AND value > 0) r
  JOIN (SELECT capture_id, character_id, release FROM captures WHERE {ONE}) c ON c.capture_id = r.capture_id
  WHERE spell_elemental(r.spell_id)
    OR (c.release, r.spell_id) IN (SELECT release, id FROM spell_jobs WHERE job = 'BLU')),
st AS (SELECT capture_id, idx, ts_ms, main_job, main_level, int + coalesce(int_bonus, 0) AS int,
    mnd + coalesce(mnd_bonus, 0) AS mnd, chr + coalesce(chr_bonus, 0) AS chr
  FROM character WHERE {ONE} AND capture_id IN (SELECT capture_id FROM s)),
lv AS (SELECT capture_id, entity_id, idx, end_idx, level FROM levels WHERE {ONE}
  AND capture_id IN (SELECT capture_id FROM s)),
w AS (SELECT s.capture_id AS capture_id, s.idx AS idx, argMax(e.weather_id, e.idx) AS weather_id
  FROM (SELECT capture_id, idx, weather_id FROM weather WHERE {ONE}
    AND capture_id IN (SELECT capture_id FROM s)) e
  JOIN s ON s.capture_id = e.capture_id WHERE e.idx <= s.idx GROUP BY s.capture_id, s.idx),
b AS (SELECT s.capture_id AS capture_id, s.idx AS idx, arraySort(groupUniqArray(e.status_id)) AS mab_buffs
  FROM (SELECT capture_id, ts_ms, ended_ms, status_id FROM effects WHERE {ONE}
    AND status_id IN {WATCHED} AND capture_id IN (SELECT capture_id FROM s)) e
  JOIN s ON s.capture_id = e.capture_id
  WHERE e.ts_ms <= s.ts_ms AND (e.ended_ms IS NULL OR e.ended_ms > s.ts_ms) AND s.actor_id = s.me
  GROUP BY s.capture_id, s.idx),
{CHANGES}
SELECT s.capture_id AS capture_id, s.idx AS idx, s.ts_ms AS ts_ms, s.client_version AS client_version,
  s.actor_id AS actor_id, s.target_id AS target_id, n.entity_name AS mob_name, s.zone_id AS zone_id,
  if(l.end_idx IS NULL OR s.idx <= l.end_idx, l.level, NULL) AS mob_level,
  s.spell_id AS spell_id, if(spell_elemental(s.spell_id), 'nuke', 'blue_magic') AS kind,
  s.message AS message, s.value AS damage, s.actor_id = s.me AS recorder,
  if(recorder, t.main_job, NULL) AS job, if(recorder, t.main_level, NULL) AS job_level,
  if(recorder, t.int, NULL) AS int, if(recorder, t.mnd, NULL) AS mnd, if(recorder, t.chr, NULL) AS chr,
  recorder AND {fresh("t.ts_ms", "ch.ts")} AS stats_fresh,
  toInt32(intDiv((intDiv(s.ts_ms, 1000) - 1009810800) * 25, 86400) % 8) AS vana_day,
  w.weather_id AS weather_id, if(recorder, og.ts, NULL) AS outfit_ms,
  if(recorder, coalesce(b.mab_buffs, []), []) AS mab_buffs
FROM s
LEFT JOIN w ON w.capture_id = s.capture_id AND w.idx = s.idx
LEFT JOIN b ON b.capture_id = s.capture_id AND b.idx = s.idx
ASOF LEFT JOIN st t ON t.capture_id = s.capture_id AND t.idx <= s.idx
ASOF LEFT JOIN chg ch ON ch.capture_id = s.capture_id AND ch.ts <= s.ts_ms
ASOF LEFT JOIN gch og ON og.capture_id = s.capture_id AND og.ts <= s.ts_ms
ASOF LEFT JOIN lv l ON l.capture_id = s.capture_id AND l.entity_id = s.target_id AND l.idx <= s.idx
ASOF LEFT JOIN {NAMES} n ON n.capture_id = s.capture_id AND n.entity_id = s.target_id AND n.idx <= s.idx
{MATERIALIZE}
"""


class MagicCasts(Derived):
    name = "magic_casts"
    version = 1
    doc = "Each Blue Magic or elemental damage spell on a mob, with the recorder's stats and context."
    reads = frozenset({"decode", "immunity", "character", "effects", "weather", "entity_changes", "levels"})
    order = "zone_id, mob_name, spell_id, ts_ms"
    sql = SQL
    tables = (
        Table(
            "magic_casts",
            "One row per Blue Magic or elemental magic damage result on a mob (spell_results, messages 2,"
            " 252, and 264), by anyone in view. On the recorder's own casts it carries its job, INT, MND,"
            " and CHR from the last status update (0x061) and whether they still stood (freshness.py), when"
            " its outfit was put on, the zone's weather, the Vana'diel day, and its active Magic Atk. Bonus"
            " effects of unknown size, for mobstats' stat fits.",
            (
                Column("actor_id", None, "Who cast."),
                Column("target_id", None, "The mob."),
                Column("mob_name", None, "The mob's name as the client spells it, as the bestiary's."),
                Column("zone_id", None, "The zone."),
                Column("mob_level", None, "The level widescan or /check last gave this life of the mob."),
                Column("spell_id", None, "The spell, as retail-resources' spells number it."),
                Column("kind", None, "blue_magic or nuke (elemental magic)."),
                Column("message", None, "2 damage, 252 a magic burst, 264 an area spell's further target."),
                Column("damage", None, "The damage dealt."),
                Column("recorder", None, "Whether the recording character cast."),
                Column("job", None, "The recorder's main job then."),
                Column("job_level", None, "Its main job level."),
                Column("int", None, "The recorder's INT, base plus bonus, from its last 0x061."),
                Column("mnd", None, "Its MND."),
                Column("chr", None, "Its CHR."),
                Column("stats_fresh", None, "Whether no gear or effect change came since that 0x061."),
                Column(
                    "vana_day",
                    None,
                    "The Vana'diel day from the packet's time: 0 Firesday to 7 Darksday, in element order.",
                ),
                Column("weather_id", None, "The zone's weather then, as weather sends it."),
                Column(
                    "outfit_ms",
                    None,
                    "When the recorder's last real gear change before the cast came: casts sharing it wore"
                    " one outfit.",
                ),
                Column(
                    "mab_buffs",
                    None,
                    "The recorder's active effects among the watched Magic Atk. Bonus ones (190, 313, 602,"
                    " 612).",
                ),
            ),
        ),
    )
