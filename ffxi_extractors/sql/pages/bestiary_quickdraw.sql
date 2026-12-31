-- A mob page's Quick Draw block, a row per kind: mdb is the mob's estimated Magic Defense Bonus
-- (quickdraw_mdb; id the estimate, lo and hi the range seen, n the shots it fits exactly, of the shots
-- used, flags the counts the card shows beside it); sleep and sleep_none are Light Shot's effect (id the
-- status it landed, n of of attempts that landed or had no effect, the no-effect side immunity evidence);
-- dispel and dispel_none are Dark Shot's (id each status it removed, of the attempts). proofs are up to 3
-- packets in Lens.
WITH
q AS (SELECT *, concat('https://lens.sruon.dev/c/', capture_id, '#packet=', toString(idx)) AS url
  FROM quickdraw_shots WHERE zone_id = {zone:Int64} AND mob_name = {name:String}
    AND capture_id NOT IN (SELECT capture_id FROM capture_trust FINAL WHERE trust = 'flagged')),
rl AS (SELECT max(release) AS release FROM captures WHERE capture_id IN (SELECT capture_id FROM q)),
sn AS (SELECT id, any(name) AS name FROM names
  WHERE release = (SELECT release FROM rl) AND kind = 'status' GROUP BY id),
li AS (SELECT anyIf(status_id, message = 141) AS id, countIf(message = 141) AS slept,
    countIf(message IN (323, 324)) AS missed, count() AS tries, uniqExact(capture_id) AS caps,
    arraySlice(arraySort(x -> cityHash64(x), groupArrayIf(url, message = 141)), 1, 3) AS slept_proofs,
    arraySlice(arraySort(x -> cityHash64(x), groupArrayIf(url, message IN (323, 324))), 1, 3) AS missed_proofs
  FROM q WHERE action_id = 131 AND message IN (141, 323, 324)),
da AS (SELECT countIf(message IN (323, 324)) AS missed, count() AS tries, uniqExact(capture_id) AS caps,
    arraySlice(arraySort(x -> cityHash64(x), groupArrayIf(url, message IN (323, 324))), 1, 3) AS missed_proofs
  FROM q WHERE action_id = 132 AND message IN (322, 323, 324)),
di AS (SELECT status_id AS id, count() AS n, uniqExact(capture_id) AS caps,
    arraySlice(arraySort(x -> cityHash64(x), groupArray(url)), 1, 3) AS proofs
  FROM q WHERE action_id = 132 AND message = 322 GROUP BY status_id)
SELECT * FROM (
SELECT 'mdb' AS kind, toInt64(m.est) AS id, '' AS name, toInt64(m.exact) AS n, toInt64(m.shots) AS of,
  toNullable(toInt64(m.lo)) AS lo, toNullable(toInt64(m.hi)) AS hi, toInt64(m.captures) AS captures,
  m.ambiguous AS ambiguous, toInt64(m.unexplained) AS unexplained, toInt64(m.post_patch) AS post_patch,
  m.proofs AS proofs
FROM quickdraw_mdb m WHERE m.zone_id = {zone:Int64} AND m.mob_name = {name:String}
UNION ALL
SELECT 'sleep', toInt64(li.id), coalesce(any(sn.name), ''), toInt64(li.slept), toInt64(li.tries),
  NULL, NULL, toInt64(li.caps), false, 0, 0, li.slept_proofs
FROM li LEFT JOIN sn ON sn.id = li.id WHERE li.slept > 0
GROUP BY li.id, li.slept, li.tries, li.caps, li.slept_proofs
UNION ALL
SELECT 'sleep_none', 0, '', toInt64(missed), toInt64(tries), NULL, NULL, toInt64(caps), false, 0, 0,
  missed_proofs
FROM li WHERE missed > 0
UNION ALL
SELECT 'dispel', toInt64(di.id), coalesce(any(sn.name), ''), toInt64(di.n),
  (SELECT toInt64(tries) FROM da), NULL, NULL, toInt64(di.caps), false, 0, 0, di.proofs
FROM di LEFT JOIN sn ON sn.id = di.id GROUP BY di.id, di.n, di.caps, di.proofs
UNION ALL
SELECT 'dispel_none', 0, '', toInt64(missed), toInt64(tries), NULL, NULL, toInt64(caps), false, 0, 0,
  missed_proofs
FROM da WHERE missed > 0)
ORDER BY kind, n DESC, id
