-- A mob page's Soul Plates: what plates of this mob carry, the reflectors forged from them, and what the
-- Pankration counters read back, over every capture but Flagged ones.
-- A plate is the mob's when a trapper's hit tied it on camera in this zone (trapped = 1; the hit's mob
-- packed like the page's name, since the world's names drop the spaces the bestiary keeps, or the plate's
-- own packed name when no update named the mob), or when its packed name is the page's name with spaces and
-- punctuation left out, cut to 16 characters; the name tier (trapped = 0) says nothing about the zone, so
-- another zone's mob of the same name shows it too.
-- Reflectors and the counters' readouts carry no name, only pool_id: the plates' pools tie them to the mob.
-- part: plate (one per distinct plate content, n its captures), reflector (one per pet: pool and name words,
-- its newest state), reading (a Colosseum counter's readout: the mob's main and support job, family, FP),
-- or name (kind pankration or family, naming every id the other parts use, in the newest release involved).
WITH
  substring(replaceRegexpAll({name:String}, '[^0-9A-Za-z]', ''), 1, 16) AS packed,
  flagged AS (SELECT capture_id FROM capture_trust FINAL WHERE trust = 'flagged'),
  p AS (SELECT *, coalesce(zone_id = {zone:Int64}
        AND substring(replaceRegexpAll(coalesce(mob_name, name), '[^0-9A-Za-z]', ''), 1, 16) = packed, 0)
      AS trapped
    FROM soul_plates WHERE capture_id NOT IN flagged
      AND (name = packed OR coalesce(zone_id = {zone:Int64}
        AND substring(replaceRegexpAll(mob_name, '[^0-9A-Za-z]', ''), 1, 16) = packed, 0))),
  pools AS (SELECT DISTINCT pool_id FROM p WHERE pool_id IS NOT NULL),
  r AS (SELECT * FROM soul_reflectors WHERE capture_id NOT IN flagged AND pool_id IN pools),
  d AS (SELECT * FROM soul_readings WHERE capture_id NOT IN flagged
    AND ((kind = 'reflector' AND pool_id IN pools) OR (kind = 'plate' AND name = packed))),
  rl AS (SELECT max(release) AS release FROM captures WHERE capture_id IN (
    SELECT capture_id FROM p UNION ALL SELECT capture_id FROM r UNION ALL SELECT capture_id FROM d)),
  ids AS (SELECT DISTINCT id FROM (
    SELECT toInt64(skill_id) AS id FROM p UNION ALL SELECT arrayJoin(skill_ids) FROM r
    UNION ALL SELECT toInt64(skill_id) FROM d UNION ALL SELECT arrayJoin(skill_ids) FROM d
    UNION ALL SELECT toInt64(main_job) FROM d WHERE main_job > 0
    UNION ALL SELECT toInt64(support_job + 30) FROM d WHERE support_job > 0) WHERE id IS NOT NULL)
SELECT * FROM (
SELECT 'plate' AS part, NULL AS kind, NULL AS id, NULL AS label,
  any(item_id) AS item_id, name AS plate_name, pool_id, level, skill_id, NULL AS skill_level, fp, quality,
  max(trapped) AS trapped, NULL AS main_job, NULL AS support_job, NULL AS family_id,
  NULL AS name_first, NULL AS name_second, NULL AS exp,
  NULL AS discipline, NULL AS temperament, NULL AS aggressiveness, NULL AS fp_used, NULL AS fp_capacity,
  emptyArrayInt64() AS skill_ids, emptyArrayInt64() AS skill_levels,
  toInt64(uniqExact(capture_id)) AS n,
  argMax(concat('https://lens.sruon.dev/c/', capture_id, '#packet=',
      toString(ifNull(if(trapped = 1, trap_idx, idx), idx))),
    (trapped, ts_ms, idx)) AS lens_url
FROM p GROUP BY name, pool_id, level, skill_id, fp, quality
UNION ALL
SELECT 'reflector', NULL, NULL, NULL,
  argMax(item_id, (level, exp, ts_ms)) AS item_id, NULL, pool_id,
  argMax(level, (level, exp, ts_ms)) AS level, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
  name_first, name_second,
  argMax(exp, (level, exp, ts_ms)) AS exp,
  argMax(discipline, (level, exp, ts_ms)) AS discipline,
  argMax(temperament, (level, exp, ts_ms)) AS temperament,
  argMax(aggressiveness, (level, exp, ts_ms)) AS aggressiveness, NULL, NULL,
  argMax(skill_ids, (level, exp, ts_ms)) AS skill_ids,
  argMax(skill_levels, (level, exp, ts_ms)) AS skill_levels,
  toInt64(uniqExact(capture_id)) AS n,
  argMax(concat('https://lens.sruon.dev/c/', capture_id, '#packet=', toString(idx)), (level, exp, ts_ms))
FROM r GROUP BY pool_id, name_first, name_second
UNION ALL
SELECT if(kind = 'plate', 'reading_plate', 'reading'), NULL, NULL, NULL,
  any(item_id), any(name), pool_id, level, skill_id, skill_level, fp, NULL, NULL,
  main_job, support_job, family_id, name_first, name_second, any(exp),
  any(discipline), any(temperament), any(aggressiveness), any(fp_used), any(fp_capacity),
  skill_ids, skill_levels, toInt64(uniqExact(capture_id)),
  argMax(concat('https://lens.sruon.dev/c/', capture_id, '#packet=', toString(idx)), (ts_ms, idx))
FROM d GROUP BY kind, pool_id, level, skill_id, skill_level, fp, main_job, support_job, family_id,
  name_first, name_second, skill_ids, skill_levels
UNION ALL
SELECT 'name', 'pankration', id, any(name),
  NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
  NULL, NULL, NULL, emptyArrayInt64(), emptyArrayInt64(), NULL, NULL
FROM pankration_names WHERE release = (SELECT release FROM rl) AND id IN ids GROUP BY id
UNION ALL
SELECT 'name', 'family', id, any(name),
  NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
  NULL, NULL, NULL, emptyArrayInt64(), emptyArrayInt64(), NULL, NULL
FROM family_names WHERE release = (SELECT release FROM rl)
  AND id IN (SELECT DISTINCT family_id FROM d WHERE family_id IS NOT NULL) GROUP BY id
) ORDER BY part, trapped DESC, n DESC, level
