from ffxi_extractors.extract import NAMES, ONE, Column, Derived, Table
from ffxi_extractors.facts.freshness import CHANGES, fresh

# Effects on the recorder that cut a hit's damage by an amount the packets do not carry (client status ids):
# Stoneskin, Invincible, Sentinel, Phalanx, Perfect Defense, Rampart. A mob's attack bounds leave hits
# under any out.
REDUCERS = (37, 50, 62, 116, 283, 623)
# Effects on the recorder that raise its critical hit rate or force crits: Mighty Strikes, Sneak Attack,
# Trick Attack, Fighter's Roll, Warrior's Charge, Assassin's Charge, Building Flourish, Innin, Climactic
# Flourish, Blood Rage, Impetus, Striking Flourish, Ternary Flourish, Brazen Rush, Inner Strength.
CRITS = (44, 65, 87, 310, 340, 342, 375, 421, 443, 460, 461, 468, 472, 490, 491)


def _active(name: str, ids: tuple[int, ...]) -> str:
    """A CTE of how many effects among ids were active from each time on, per capture: each application
    counts up at its start and down at its end, summed in time order, for an ASOF join on ts."""
    return f"""{name} AS (SELECT capture_id, ts,
    sum(d) OVER (PARTITION BY capture_id ORDER BY ts ROWS UNBOUNDED PRECEDING) AS active
  FROM (SELECT capture_id, ts, sum(d) AS d FROM (
      SELECT capture_id, ts_ms AS ts, 1 AS d FROM effects WHERE {ONE} AND status_id IN {ids}
      UNION ALL
      SELECT capture_id, ended_ms, -1 FROM effects
      WHERE {ONE} AND status_id IN {ids} AND ended_ms IS NOT NULL)
    GROUP BY capture_id, ts))"""


# One row per melee swing (action_results of category 1), with who swung and the recorder's stats from its
# last status update (0x061) and /checkparam before the swing, and whether each still stood (freshness.py).
SQL = f"""
WITH
c AS (SELECT capture_id, character_id FROM captures WHERE {ONE}),
ent AS {NAMES},
lv AS (SELECT capture_id, entity_id, idx, end_idx, level FROM levels WHERE {ONE}),
st AS (SELECT capture_id, idx, ts_ms, main_job, main_level, defense, vit + coalesce(vit_bonus, 0) AS vit,
    dex + coalesce(dex_bonus, 0) AS dex
  FROM character WHERE {ONE}),
pm AS (SELECT capture_id, idx, ts_ms, accuracy FROM character_params WHERE {ONE} AND kind = 'main'),
ps AS (SELECT capture_id, idx, ts_ms, accuracy FROM character_params WHERE {ONE} AND kind = 'sub'),
pd AS (SELECT capture_id, idx, ts_ms, defense FROM character_params WHERE {ONE} AND kind = 'defense'),
a AS (SELECT capture_id, idx, zone_id, actor_is_mob FROM actions WHERE {ONE} AND category = 1 AND NOT resend),
{CHANGES},
{_active("red", REDUCERS)},
{_active("cr", CRITS)}
SELECT r.capture_id AS capture_id, r.idx AS idx, r.ts_ms AS ts_ms, r.client_version AS client_version,
  a.zone_id AS zone_id, r.actor_id AS attacker_id, n.entity_name AS attacker_name,
  a.actor_is_mob AS attacker_is_mob,
  if(l.end_idx IS NULL OR r.idx <= l.end_idx, l.level, NULL) AS attacker_level, r.target_id AS target_id,
  r.target_id = c.character_id AS target_is_recorder, if(target_is_recorder, s.main_job, NULL) AS target_job,
  if(target_is_recorder, s.main_level, NULL) AS target_level,
  if(target_is_recorder, s.defense, NULL) AS target_defense,
  if(target_is_recorder, s.vit, NULL) AS target_vit, r.result_index AS swing, r.sub_kind AS hand,
  r.message AS outcome, r.value AS damage, r.message = 67 AS crit,
  tn.entity_name AS target_name, r.actor_id = c.character_id AS by_recorder, s.main_job AS recorder_job,
  s.main_level AS recorder_level,
  if(by_recorder AND (tl.end_idx IS NULL OR r.idx <= tl.end_idx), tl.level, NULL) AS target_mob_level,
  {fresh("s.ts_ms", "g.ts")} AS status_fresh,
  if(by_recorder, multiIf(r.sub_kind = 0, pm.accuracy, r.sub_kind = 1, ps.accuracy, NULL), NULL) AS accuracy,
  by_recorder AND r.sub_kind IN (0, 1) AND {fresh("pm.ts_ms", "g.ts")} AS accuracy_fresh,
  if(by_recorder, s.dex, NULL) AS dex,
  if(target_is_recorder AND {fresh("pd.ts_ms", "g.ts")}, pd.defense, NULL) AS checked_defense,
  target_is_recorder AND coalesce(red.active, 0) > 0 AS reduced,
  by_recorder AND coalesce(cr.active, 0) > 0 AS crit_boosted
FROM (SELECT * FROM action_results WHERE {ONE} AND category = 1) r
JOIN a ON a.capture_id = r.capture_id AND a.idx = r.idx
JOIN c ON c.capture_id = r.capture_id
ASOF LEFT JOIN ent n ON n.capture_id = r.capture_id AND n.entity_id = r.actor_id AND n.idx <= r.idx
ASOF LEFT JOIN ent tn ON tn.capture_id = r.capture_id AND tn.entity_id = r.target_id AND tn.idx <= r.idx
ASOF LEFT JOIN lv l ON l.capture_id = r.capture_id AND l.entity_id = r.actor_id AND l.idx <= r.idx
ASOF LEFT JOIN lv tl ON tl.capture_id = r.capture_id AND tl.entity_id = r.target_id AND tl.idx <= r.idx
ASOF LEFT JOIN st s ON s.capture_id = r.capture_id AND s.idx <= r.idx
ASOF LEFT JOIN pm ON pm.capture_id = r.capture_id AND pm.idx <= r.idx
ASOF LEFT JOIN ps ON ps.capture_id = r.capture_id AND ps.idx <= r.idx
ASOF LEFT JOIN pd ON pd.capture_id = r.capture_id AND pd.idx <= r.idx
ASOF LEFT JOIN chg g ON g.capture_id = r.capture_id AND g.ts <= r.ts_ms
ASOF LEFT JOIN red ON red.capture_id = r.capture_id AND red.ts <= r.ts_ms
ASOF LEFT JOIN cr ON cr.capture_id = r.capture_id AND cr.ts <= r.ts_ms
"""


class Melee(Derived):
    name = "melee"
    version = 2  # 2: the recorder's accuracy, DEX, checked defense, effects, and freshness
    doc = (
        "Each melee swing, with who swung and, at the recorder, the recorder's defence, VIT, and level then."
    )
    reads = frozenset({"decode", "entity_changes", "actions", "levels", "character", "effects"})
    order = "attacker_name, zone_id, capture_id, idx"
    sql = SQL
    tables = (
        Table(
            "melee",
            "One row per melee swing (action_results, category 1, resends skipped). A swing at the recorder"
            " carries the recorder's stats from its last status update (0x061) before it; before any, they"
            " are empty. Damage is base times pDIF, and pDIF follows attack over defence, so a mob's top"
            " non-crit hits by target_defense bound its attack.",
            (
                Column("zone_id", None, "The zone the character was in."),
                Column("attacker_id", None, "Who swung."),
                Column("attacker_name", None, "Its name as the client spells it."),
                Column("attacker_is_mob", None, "Whether it is one of the zone's own mobs."),
                Column("attacker_level", None, "The level widescan or /check last gave this life of it."),
                Column("target_id", None, "Who it swung at."),
                Column("target_is_recorder", None, "Whether that is the recording character."),
                Column("target_job", None, "The recorder's main job, at the recorder."),
                Column("target_level", None, "The recorder's main job level."),
                Column("target_defense", None, "The recorder's defence (0x061 statusdata.def)."),
                Column("target_vit", None, "The recorder's VIT, base plus bonus."),
                Column("swing", None, "The swing's place in the round, from 0."),
                Column("hand", None, "sub_kind: 0 main hand, 1 off hand, 2 and 3 kicks."),
                Column("outcome", None, "The result's message: 1 a hit, 67 a crit, 15 a miss, ..."),
                Column("damage", None, "The damage, for a hit."),
                Column("crit", None, "Whether it was a critical hit (message 67)."),
                Column("target_name", None, "Its name as the client spells it, as the bestiary names mobs."),
                Column("by_recorder", None, "Whether the recording character swung."),
                Column("recorder_job", None, "The recorder's main job then, whoever swung."),
                Column("recorder_level", None, "The recorder's main job level then."),
                Column(
                    "target_mob_level",
                    None,
                    "For the recorder's swing, the level widescan or /check last gave its target.",
                ),
                Column(
                    "status_fresh",
                    None,
                    "Whether no gear change (0x050) and no effect gained or lost came since the last 0x061,"
                    " so target_defense, target_vit, and dex still stood.",
                ),
                Column(
                    "accuracy",
                    None,
                    "For the recorder's swing, its hand's accuracy from the last /checkparam.",
                ),
                Column(
                    "accuracy_fresh", None, "Whether no gear or effect change came since that /checkparam."
                ),
                Column(
                    "dex", None, "For the recorder's swing, its DEX, base plus bonus, from the last 0x061."
                ),
                Column(
                    "checked_defense",
                    None,
                    "At the recorder, its defense from a /checkparam that still stood.",
                ),
                Column(
                    "reduced",
                    None,
                    "At the recorder, whether an effect that cuts physical damage by an unsent amount was on"
                    " it: 37 Stoneskin, 50 Invincible, 62 Sentinel, 116 Phalanx, 283 Perfect Defense, 623"
                    " Rampart.",
                ),
                Column(
                    "crit_boosted",
                    None,
                    "For the recorder's swing, whether an effect that raises critical hit rate or forces"
                    " crits was on it (44, 65, 87, 310, 340, 342, 375, 421, 443, 460, 461, 468, 472, 490,"
                    " 491).",
                ),
            ),
        ),
    )
