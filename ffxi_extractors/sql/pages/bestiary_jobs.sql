-- A mob page's job signs: what the mob did that points to a job, a row per card (model), sign, and what it
-- names, with the jobs that give it at the mob's top level, its count n of its chances, and up to 3 packets.
-- double: rounds whose first swing hit that swung twice (Double Attack), of those rounds; triple: rounds of 3
-- or more swings (Triple Attack); zanshin: a second swing after a missed first, clearly more often than
-- after a hit (Zanshin, the mob card's Possible Zanshin rule); two_hands: rounds with an off-hand swing,
-- fists or two weapons (Martial Arts, Dual Wield); kicks: rounds with a kick (Kick Attacks); guard and
-- counter: swings at it it guarded or countered (Guard, Counter), of the swings at it; resist: a
-- "Resist!" (trait_resist) to a status, of the casts of its spells, jobs none when no job has the trait
-- (gear or the mob's kind); spell: a spell it cast, idle or in a fight, id the spell, jobs those that learn
-- it by its level; fast_cast: the fast_cast view's mob, id the percent faster, n its spells, of its casts;
-- celerity: the elemental_celerity view's mob, its elemental magic faster than its other spells (Elemental
-- Celerity: BLM from 50, GEO from 55), id the percent faster, n its elemental spells, of their casts;
-- ranged: its ranged attacks (3 or more), n the shots; pet: the entity after it in a capture, named as a
-- mob's wyvern, avatar or elemental, or automaton (status), whose id is a pet's slot, n the captures that saw
-- it; two_hour and ability: a job's two-hour or ability used as a TP move, id the mob skill, which a mob of
-- another job can use too; fast_tp: its TP moves come with too little TP behind them (tp_fast, setup.sql: Regain or
-- Store TP), id the median TP its hits explained, n the stretches under 1,000, of the stretches scored
-- (tp_scored); tp_free: a move that keeps coming with too little while its other moves do not (tp_free_shown), so
-- it costs no TP, id the move, n its short uses, of its scored ones. Both at the card's median delay, with 20
-- auto-attack intervals or more, Meikyo Shisui's fights and a mob named as a pet left out, and name no jobs.
-- Moves that cost no TP (tp_free, and those shown) join the stretches around them (tp_stretches). A double or
-- triple in over 60% of rounds is the mob's kind's attack, no trait; mdb: the mob's estimated Magic Defense
-- Bonus (quickdraw_mdb), id the estimate, n its exact shots, of the shots used, jobs those whose Magic
-- Defense Bonus trait at the mob's top level gives it, which an NM's native value can mimic.
-- Thresholds: 30 rounds and 3 doubles, 2 triples, 3 kicks at 3%; off hands in half of 20 rounds; 3 guards
-- or counters at 1% of 200 swings at it.
WITH
-- The mob's kept fights, from bestiary_fights directly: a CTE is run again at every reference, and the
-- bestiary view's one-copy-per-fight join aggregates the whole archive each time, which put this query,
-- alone in reading f some fifteen times, past the reader's memory. Copies of a fight share its zone and
-- mob, so the owner is found within the mob's own rows, a primary key scan. MATERIALIZED runs it once where
-- the reader's profile sets enable_materialized_cte, as Scholar's does: at each of its some fifteen
-- references, a mob of 4,000 fights (Lady Lilith) took 5.7 GiB, once 0.6 GiB. ClickHouse ignores it elsewhere.
f AS MATERIALIZED (SELECT b.capture_id AS capture_id, b.idx AS idx, b.end_idx AS end_idx, b.mob_id AS mob_id,
    coalesce(b.model_id, -1) AS model, b.level AS level, b.rounds AS rounds, b.first_swings AS first_swings,
    b.spells AS spells, b.idle_spells AS idle_spells, b.taken AS taken, b.tp AS tp, b.delays AS delays,
    b.tp_gain AS tp_gain
  FROM bestiary_fights b
  JOIN (SELECT fight_key, min(capture_id) AS owner FROM bestiary_fights
      WHERE zone_id = {zone:Int64} AND mob_name = {name:String}
        AND capture_id NOT IN (SELECT capture_id FROM capture_trust FINAL WHERE trust = 'flagged')
      GROUP BY fight_key) k ON k.fight_key = b.fight_key AND k.owner = b.capture_id
  WHERE b.zone_id = {zone:Int64} AND b.mob_name = {name:String}),
lv AS (SELECT model, max(level) AS top FROM f GROUP BY model),
-- Each trait, the status a resist trait guards, and the jobs that hold it from a level (BG Wiki's job
-- traits; blue magic's left out).
tr AS (SELECT * FROM VALUES('sign String, status String, job String, level Int32',
  ('double', '', 'WAR', 25), ('triple', '', 'THF', 55), ('zanshin', '', 'SAM', 20), ('kicks', '', 'MNK', 51),
  ('two_hands', '', 'MNK', 1), ('two_hands', '', 'PUP', 1), ('two_hands', '', 'NIN', 10),
  ('two_hands', '', 'DNC', 20), ('two_hands', '', 'THF', 83), ('fast_cast', '', 'RDM', 15),
  ('celerity', '', 'BLM', 50), ('celerity', '', 'GEO', 55),
  ('guard', '', 'MNK', 1), ('guard', '', 'PUP', 1), ('counter', '', 'MNK', 10),
  ('ranged', '', 'RNG', 1), ('ranged', '', 'COR', 1), ('ranged', '', 'NIN', 1), ('ranged', '', 'THF', 1),
  ('pet', 'wyvern', 'DRG', 1), ('pet', 'avatar', 'SMN', 1), ('pet', 'automaton', 'PUP', 1),
  ('resist', 'sleep', 'PLD', 20), ('resist', 'poison', 'RNG', 20), ('resist', 'paralyze', 'DRK', 20),
  ('resist', 'paralyze', 'COR', 5), ('resist', 'blind', 'SAM', 5), ('resist', 'silence', 'BRD', 5),
  ('resist', 'silence', 'SCH', 10), ('resist', 'petrify', 'RDM', 10), ('resist', 'virus', 'WAR', 5),
  ('resist', 'bind', 'NIN', 10), ('resist', 'gravity', 'THF', 20), ('resist', 'slow', 'BST', 15),
  ('resist', 'slow', 'PUP', 10), ('resist', 'slow', 'SMN', 20), ('resist', 'slow', 'DNC', 20),
  ('resist', 'stun', '', 0))),
mel AS (SELECT model, sum(length(rounds)) AS rn, sum(arrayCount(r -> r.main_hand >= 3, rounds)) AS r3,
    sum(arrayCount(r -> r.off_hand > 0, rounds)) AS r_off, sum(arrayCount(r -> r.kicks > 0, rounds)) AS r_kick,
    sum(arrayCount(x -> NOT x.first_missed, first_swings)) AS hn,
    sum(arrayCount(x -> NOT x.first_missed AND x.main_hand = 2, first_swings)) AS h2,
    sum(arrayCount(x -> x.first_missed, first_swings)) AS mn,
    sum(arrayCount(x -> x.first_missed AND x.main_hand = 2, first_swings)) AS m2
  FROM f GROUP BY model),
-- Swings at it, by anyone but the zone's own mobs.
at AS (SELECT f.model AS model, r.capture_id AS capture_id, r.idx AS idx, r.swings AS swings, r.guarded AS guarded,
    r.countered AS countered
  FROM attack_rounds r JOIN f ON f.capture_id = r.capture_id AND f.mob_id = r.target_id
  WHERE r.capture_id IN (SELECT capture_id FROM f) AND r.idx BETWEEN f.idx AND f.end_idx AND NOT r.actor_is_mob),
dr AS (SELECT model, sum(swings) AS sw, sum(guarded) AS gu, sum(countered) AS co FROM at GROUP BY model),
ms AS (
  SELECT model, 'double' AS sign, h2 AS n, hn AS of FROM mel WHERE hn >= 30 AND h2 >= 3 AND h2 <= 0.6 * hn
  UNION ALL SELECT model, 'triple', r3, rn FROM mel WHERE rn >= 30 AND r3 >= 2 AND r3 <= 0.6 * rn
  UNION ALL SELECT model, 'zanshin', m2, mn FROM mel
    WHERE m2 > 0 AND tupleElement(wilson(m2, mn, 1.96), 'lo') > tupleElement(wilson(h2, hn, 1.96), 'hi')
  UNION ALL SELECT model, 'two_hands', r_off, rn FROM mel WHERE rn >= 20 AND r_off >= 0.5 * rn
  UNION ALL SELECT model, 'kicks', r_kick, rn FROM mel WHERE rn >= 30 AND r_kick >= 3 AND r_kick >= 0.03 * rn
  UNION ALL SELECT model, 'guard', gu, sw FROM dr WHERE sw >= 200 AND gu >= 3 AND gu >= 0.01 * sw
  UNION ALL SELECT model, 'counter', co, sw FROM dr WHERE sw >= 200 AND co >= 3 AND co >= 0.01 * sw),
-- A round as one sign's example: one at a time, kicks before off hands before swings.
ar AS (SELECT f.model AS model, r.capture_id AS capture_id, r.idx AS idx, r.main_hand AS mh, r.off_hand AS oh,
    r.kicks AS k
  FROM attack_rounds r JOIN f ON f.capture_id = r.capture_id AND f.mob_id = r.actor_id
  WHERE r.capture_id IN (SELECT capture_id FROM f) AND r.idx BETWEEN f.idx AND f.end_idx AND r.actor_is_mob
    AND r.targets = 1 AND NOT r.cut_short),
m1 AS (SELECT capture_id, idx, any(miss) != 0 AS missed FROM action_results
  WHERE capture_id IN (SELECT capture_id FROM f) AND (capture_id, idx) IN (SELECT capture_id, idx FROM ar WHERE mh = 2)
    AND category = 1 AND target_index = 0 AND result_index = 0 GROUP BY capture_id, idx),
mp AS (SELECT model, sign, arraySlice(arraySort(x -> cityHash64(x), groupArray(url)), 1, 3) AS proofs FROM (
    SELECT ar.model AS model, multiIf(ar.k > 0, 'kicks', ar.oh > 0, 'two_hands', ar.mh >= 3, 'triple',
        ar.mh = 2 AND m1.missed, 'zanshin', ar.mh = 2, 'double', '') AS sign,
      concat('https://lens.sruon.dev/c/', ar.capture_id, '#packet=', toString(ar.idx)) AS url
    FROM ar LEFT JOIN m1 ON m1.capture_id = ar.capture_id AND m1.idx = ar.idx
    UNION ALL SELECT model, if(countered > 0, 'counter', 'guard'),
      concat('https://lens.sruon.dev/c/', capture_id, '#packet=', toString(idx)) FROM at
    WHERE guarded > 0 OR countered > 0) WHERE sign != ''
  GROUP BY model, sign),
tk AS (SELECT model, multiIf(
      t.spell IN (98, 253, 259, 273, 274, 363, 364, 376, 377, 463, 471, 576, 584, 598, 678), 'sleep',
      t.spell IN (220, 221, 222, 225, 226, 227, 350, 351, 352), 'poison',
      t.spell IN (58, 80, 341, 342, 343, 356), 'paralyze', t.spell IN (254, 276, 347, 348, 349, 361), 'blind',
      t.spell IN (59, 359), 'silence', t.spell IN (255, 365, 575), 'petrify', t.spell IN (588), 'virus',
      t.spell IN (258, 362), 'bind', t.spell IN (216, 217, 366), 'gravity',
      t.spell IN (56, 79, 344, 345, 346, 357, 421, 422, 423), 'slow', t.spell IN (252), 'stun', '') AS status,
    countIf(t.outcome = 'trait_resist') AS n, count() AS of,
    arraySlice(arraySort(x -> cityHash64(x), groupArrayIf(concat('https://lens.sruon.dev/c/', capture_id,
      '#packet=', toString(t.idx)), t.outcome = 'trait_resist')), 1, 3) AS proofs
  FROM f ARRAY JOIN taken AS t GROUP BY model, status HAVING status != '' AND n > 0),
-- Each spell's jobs: the least level any release lists.
sj AS (SELECT id, job, min(level) AS level FROM spell_jobs
  WHERE id IN (SELECT arrayJoin(arrayConcat(spells, idle_spells)) FROM f) GROUP BY id, job),
sp AS (SELECT model, s AS id, count() AS n FROM f ARRAY JOIN arrayConcat(spells, idle_spells) AS s
  WHERE s > 0 GROUP BY model, id),
ca AS (SELECT f.model AS model, a.action_id AS id,
    arraySlice(arraySort(x -> cityHash64(x), groupArray(concat('https://lens.sruon.dev/c/', a.capture_id,
      '#packet=', toString(a.idx)))), 1, 3) AS proofs
  FROM actions a JOIN f ON f.capture_id = a.capture_id AND f.mob_id = a.actor_id
  WHERE a.capture_id IN (SELECT capture_id FROM f) AND a.idx BETWEEN f.idx AND f.end_idx AND a.category = 4
    AND NOT a.resend GROUP BY model, id),
rg AS (SELECT f.model AS model, count() AS n,
    arraySlice(arraySort(x -> cityHash64(x), groupArray(concat('https://lens.sruon.dev/c/', a.capture_id,
      '#packet=', toString(a.idx)))), 1, 3) AS proofs
  FROM actions a JOIN f ON f.capture_id = a.capture_id AND f.mob_id = a.actor_id
  WHERE a.capture_id IN (SELECT capture_id FROM f) AND a.idx BETWEEN f.idx AND f.end_idx AND a.category = 2
    AND NOT a.resend GROUP BY model HAVING n >= 3),
-- A mob's pet holds the next id: Mamool Ja Spearman's is Mamool Ja's Wyvern. A mob named as a pet has none.
pe AS (SELECT f.model AS model, multiIf(e.entity_name ILIKE '%''s %wyvern', 'wyvern',
      e.entity_name ILIKE '%''s %avatar' OR e.entity_name ILIKE '%''s %elemental', 'avatar',
      e.entity_name ILIKE '%''s %automaton', 'automaton', '') AS kind,
    uniqExact(e.capture_id) AS n, uniqExact(f.capture_id) AS of,
    arraySlice(arraySort(x -> cityHash64(x), groupUniqArray(concat('https://lens.sruon.dev/c/', e.capture_id,
      '#packet=', toString(e.first)))), 1, 3) AS proofs
  FROM (SELECT DISTINCT capture_id, mob_id, model FROM f WHERE mob_id IS NOT NULL) f
  JOIN (SELECT capture_id, entity_id, any(entity_name) AS entity_name, min(idx) AS first FROM named_entities
      WHERE capture_id IN (SELECT capture_id FROM f) AND entity_name IS NOT NULL GROUP BY capture_id, entity_id) e
    ON e.capture_id = f.capture_id AND e.entity_id = f.mob_id + 1
  WHERE {name:String} NOT LIKE '%''s %' GROUP BY model, kind HAVING kind != ''),
fcp AS (SELECT model, arraySlice(arraySort(x -> cityHash64(x), groupArray(u)), 1, 3) AS proofs
  FROM ca ARRAY JOIN proofs AS u GROUP BY model),
fc AS (SELECT toInt64(round((1 - ratio) * 100)) AS id, spells, casts FROM fast_cast
  WHERE zone_id = {zone:Int64} AND mob_name = {name:String}),
ecp AS (SELECT model, arraySlice(arraySort(x -> cityHash64(x), groupArray(u)), 1, 3) AS proofs
  FROM ca ARRAY JOIN proofs AS u WHERE spell_elemental(id) GROUP BY model),
ec AS (SELECT toInt64(round((1 - ratio) * 100)) AS id, spells, casts FROM elemental_celerity
  WHERE zone_id = {zone:Int64} AND mob_name = {name:String}),
-- A job's two-hour or ability, by the mob skill ids retail sends for it.
ab AS (SELECT model, t.id AS id, count() AS n,
    arraySlice(arraySort(x -> cityHash64(x), groupArray(concat('https://lens.sruon.dev/c/', capture_id, '#packet=',
      toString(t.idx)))), 1, 3) AS proofs
  FROM f ARRAY JOIN tp AS t WHERE t.id IN (688, 1008, 689, 1010, 2777, 690, 1009, 303, 2020, 691, 1011, 692, 1012,
    693, 1013, 694, 1014, 695, 1015, 740, 1016, 696, 1018, 711, 712, 735, 736, 737, 738, 739, 1019, 730, 1020,
    3175, 731, 2105, 732, 734, 1933, 3481, 1934, 1935, 2710, 1893, 3482, 3479, 697, 698, 699, 700, 701, 702,
    703, 704, 705, 706, 707, 708, 709, 710, 713, 714, 715, 716, 733, 1017)
  GROUP BY model, id),
-- Fast TP. Each fight with the card's median delay, then each scored stretch with only tp_free's moves joined
-- across: the moves that cost no TP; then with those too: the card's fast TP.
dl AS (SELECT model, count() AS dn, quantileExact(0.5)(d) AS delay FROM f ARRAY JOIN delays AS d
  WHERE d IS NOT NULL GROUP BY model),
fd AS (SELECT f.model AS model, f.capture_id AS capture_id, f.idx AS fidx, f.tp_gain AS gains,
    tupleElement(f.tp[1], 'id') AS first, dl.delay AS delay
  FROM f JOIN dl ON dl.model = f.model
  WHERE dl.dn >= 20 AND NOT hasAny(arrayMap(x -> x.id, f.tp), [730, 1020, 3175]) AND {name:String} NOT LIKE '%''s %'),
s1 AS (SELECT model, capture_id, g.id AS move, g.idx AS idx, tp_explained(g, delay) < 1000 AS short
  FROM fd ARRAY JOIN tp_stretches(gains, first, CAST([], 'Array(Int64)')) AS g WHERE tp_scored(g, delay)),
mv AS (SELECT model, move, count() AS n, countIf(short) AS s, uniqExact(capture_id) AS caps,
    arraySlice(arraySort(x -> cityHash64(x), groupArrayIf(concat('https://lens.sruon.dev/c/', capture_id,
      '#packet=', toString(idx)), short)), 1, 3) AS proofs
  FROM s1 GROUP BY model, move),
fm AS (SELECT mv.* FROM mv JOIN (SELECT model, sum(n) AS tn, sum(s) AS ts FROM mv GROUP BY model) t
    ON t.model = mv.model
  WHERE tp_free_shown(mv.s, mv.n, t.ts - mv.s, t.tn - mv.n, mv.caps)),
s2 AS (SELECT model, capture_id, fidx, g.idx AS idx, tp_explained(g, delay) AS e
  FROM (SELECT fd.*, fr.free AS free FROM fd
    LEFT JOIN (SELECT model, groupArray(move) AS free FROM fm GROUP BY model) fr ON fr.model = fd.model)
  ARRAY JOIN tp_stretches(gains, first, free) AS g WHERE tp_scored(g, delay)),
tgc AS (SELECT model, countIf(s * 2 > n) AS caps_short FROM (
    SELECT model, capture_id, count() AS n, countIf(e < 1000) AS s FROM s2 GROUP BY model, capture_id)
  GROUP BY model),
ft AS (SELECT s2.model AS model, toInt64(quantileExact(0.5)(e)) AS id, countIf(e < 1000) AS n, count() AS of,
    arraySlice(arraySort(x -> cityHash64(x), groupArrayIf(concat('https://lens.sruon.dev/c/', capture_id,
      '#packet=', toString(idx)), e < 1000)), 1, 3) AS proofs
  FROM s2 JOIN tgc ON tgc.model = s2.model GROUP BY s2.model
  HAVING tp_fast(n, of, uniqExact(capture_id, fidx), uniqExact(capture_id), any(tgc.caps_short))),
-- Estimated Magic Defense Bonus (quickdraw_mdb), only when unambiguous with 2 exact shots or more. A
-- weak hint like two_hour: few jobs hold the trait (Magic Defense Bonus: WHM from 10, RDM from 25, RUN
-- from 10, BLU from 50 by set spells; BG Wiki and FFO agree, and both note PLD and NIN lack it), but an
-- NM can carry any value natively, so it proves nothing. jobs are those whose trait at the mob's top
-- level is the estimate; empty when no trait value matches (native, or gear).
qm AS (SELECT est, shots, exact, proofs FROM quickdraw_mdb
  WHERE zone_id = {zone:Int64} AND mob_name = {name:String} AND est > 0 AND NOT ambiguous AND exact >= 2),
mt AS (SELECT * FROM VALUES('job String, level Int32, value Int32',
  ('WHM', 10, 10), ('WHM', 30, 12), ('WHM', 50, 14), ('WHM', 70, 16), ('WHM', 81, 18), ('WHM', 91, 20),
  ('RDM', 25, 10), ('RDM', 45, 12), ('RDM', 96, 14),
  ('RUN', 10, 10), ('RUN', 30, 12), ('RUN', 50, 14), ('RUN', 70, 16), ('RUN', 76, 18), ('RUN', 91, 20),
  ('RUN', 99, 22), ('BLU', 50, 10), ('BLU', 99, 12))),
mj AS (SELECT model, arraySort(groupUniqArray(job)) AS jobs FROM (
    SELECT lv.model AS model, mt.job AS job, maxIf(mt.value, lv.top IS NULL OR mt.level <= lv.top) AS v,
      countIf(lv.top IS NULL AND mt.value = (SELECT any(est) FROM qm)) AS anyv
    FROM mt CROSS JOIN lv GROUP BY model, job)
  WHERE v = (SELECT any(est) FROM qm) OR anyv > 0 GROUP BY model),
gated AS (SELECT sign, status, lv.model AS model,
    arraySort(groupArrayIf(job, job != '' AND (lv.top IS NULL OR level <= lv.top))) AS jobs
  FROM tr CROSS JOIN lv GROUP BY sign, status, model)
SELECT * FROM (
SELECT ms.model AS model, ms.sign AS sign, toInt64(0) AS id, '' AS status, g.jobs AS jobs, toInt64(ms.n) AS n,
  toInt64(ms.of) AS of, coalesce(mp.proofs, []) AS proofs
FROM ms JOIN gated g ON g.model = ms.model AND g.sign = ms.sign AND g.status = ''
LEFT JOIN mp ON mp.model = ms.model AND mp.sign = ms.sign
UNION ALL
SELECT rg.model, 'ranged', 0, '', g.jobs, toInt64(rg.n), toInt64(rg.n), rg.proofs
FROM rg JOIN gated g ON g.model = rg.model AND g.sign = 'ranged' AND g.status = ''
UNION ALL
SELECT pe.model, 'pet', 0, pe.kind, g.jobs, toInt64(pe.n), toInt64(pe.of), pe.proofs
FROM pe JOIN gated g ON g.model = pe.model AND g.sign = 'pet' AND g.status = pe.kind
UNION ALL
SELECT tk.model, 'resist', 0, tk.status, g.jobs, toInt64(tk.n), toInt64(tk.of), tk.proofs
FROM tk JOIN gated g ON g.model = tk.model AND g.sign = 'resist' AND g.status = tk.status
UNION ALL
SELECT sp.model, 'spell', sp.id, '', arraySort(groupArrayIf(sj.job, lv.top IS NULL OR sj.level <= lv.top)),
  toInt64(any(sp.n)), toInt64(any(sp.n)), any(coalesce(ca.proofs, []))
FROM sp JOIN sj ON sj.id = sp.id JOIN lv ON lv.model = sp.model
LEFT JOIN ca ON ca.model = sp.model AND ca.id = sp.id
GROUP BY sp.model, sp.id HAVING notEmpty(groupArrayIf(sj.job, lv.top IS NULL OR sj.level <= lv.top))
UNION ALL
SELECT g.model, 'fast_cast', fc.id, '', g.jobs, toInt64(fc.spells), toInt64(fc.casts), coalesce(fcp.proofs, [])
FROM fc CROSS JOIN gated g LEFT JOIN fcp ON fcp.model = g.model WHERE g.sign = 'fast_cast'
UNION ALL
SELECT g.model, 'celerity', ec.id, '', g.jobs, toInt64(ec.spells), toInt64(ec.casts), coalesce(ecp.proofs, [])
FROM ec CROSS JOIN gated g LEFT JOIN ecp ON ecp.model = g.model WHERE g.sign = 'celerity'
UNION ALL
SELECT ab.model, if(ab.id IN (688, 1008, 689, 1010, 2777, 690, 1009, 303, 2020, 691, 1011, 692, 1012, 693, 1013,
    694, 1014, 695, 1015, 740, 1016, 696, 1018, 735, 736, 737, 738, 739, 1019, 730, 1020, 3175, 731, 2105, 732,
    734, 1933, 3481, 1934, 1935, 2710, 1893, 3482, 3479), 'two_hour', 'ability'), ab.id, '',
  [transform(ab.id, [688, 1008, 697, 698, 699, 689, 1010, 2777, 690, 1009, 303, 2020, 700, 701, 702, 703, 704,
    691, 1011, 692, 1012, 693, 1013, 705, 694, 1014, 706, 707, 695, 1015, 708, 709, 740, 1016, 1017, 710, 696,
    1018, 711, 712, 735, 736, 737, 738, 739, 1019, 713, 714, 715, 716, 730, 1020, 3175, 731, 2105, 732, 733, 1893,
    734, 1933, 3481, 1934, 1935, 2710, 3482, 3479],
   ['WAR', 'WAR', 'WAR', 'WAR', 'WAR', 'WHM', 'WHM', 'WHM', 'MNK', 'MNK', 'MNK', 'MNK', 'MNK', 'MNK', 'MNK', 'MNK',
    'MNK', 'BLM', 'BLM', 'RDM', 'RDM', 'THF', 'THF', 'THF', 'PLD', 'PLD', 'PLD', 'PLD', 'DRK', 'DRK', 'DRK', 'DRK',
    'BST', 'BST', 'BST', 'BST', 'BRD', 'BRD', 'RNG', 'RNG', 'RNG', 'RNG', 'RNG', 'RNG', 'RNG', 'RNG', 'RNG', 'RNG',
    'RNG', 'RNG', 'SAM', 'SAM', 'SAM', 'NIN', 'NIN', 'DRG', 'DRG', 'DRG', 'SMN', 'BLU', 'BLU', 'COR', 'PUP', 'DNC',
    'GEO', 'RUN'], '')], toInt64(ab.n), toInt64(ab.n), ab.proofs
FROM ab
UNION ALL
SELECT ft.model, 'fast_tp', ft.id, '', CAST([], 'Array(String)'), toInt64(ft.n), toInt64(ft.of), ft.proofs FROM ft
UNION ALL
SELECT fm.model, 'tp_free', toInt64(fm.move), '', CAST([], 'Array(String)'), toInt64(fm.s), toInt64(fm.n), fm.proofs
FROM fm
UNION ALL
SELECT lv.model, 'mdb', toInt64(qm.est), '', coalesce(mj.jobs, CAST([], 'Array(String)')),
  toInt64(qm.exact), toInt64(qm.shots), qm.proofs
FROM qm CROSS JOIN lv LEFT JOIN mj ON mj.model = lv.model)
ORDER BY model, sign, id, status
