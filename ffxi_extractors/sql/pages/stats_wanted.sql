-- The Wanted page's captures that would settle a mob stat (mob_stats_wanted): the research's standing list
-- first, then each mob close to a bar or bounded on one side, the most sampled first, with its zone's name in
-- the newest release.
SELECT w.kind AS kind, w.stat AS stat, w.method AS method, w.zone_id AS zone, z.name AS zone_name,
  w.mob_name AS mob, w.level AS level, w.have AS have, w.bar AS bar, w.capture AS capture
FROM mob_stats_wanted w
LEFT JOIN (SELECT id, any(name) AS name FROM zone_names WHERE release = (SELECT max(release) FROM captures)
  GROUP BY id) z ON z.id = w.zone_id
ORDER BY w.kind != 'research', w.have / greatest(w.bar, 1) DESC, w.mob_name, w.stat
