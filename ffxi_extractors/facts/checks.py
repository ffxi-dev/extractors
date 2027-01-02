from ffxi_extractors.extract import NAMES, ONE, Column, Derived, Table
from ffxi_extractors.facts.freshness import CHANGES, fresh

# The bounds a /check reply sets, from the recorder's accuracy and attack then (BG Wiki, Accuracy and
# pDIF). Evasion: low when ACC >= EVA + 10, high when ACC < EVA - 30, read before level correction (FFO
# ++). FFO's wording puts each edge one point over, which shifts the bounds but not their width. Defense:
# high below an ATT/DEF of 1, low above 1.25; neither wiki confirms it, so it is a bound only.
SQL = f"""
WITH
k AS (SELECT * FROM checks WHERE {ONE}),
st AS (SELECT capture_id, idx, ts_ms, attack, main_level FROM character WHERE {ONE} AND attack > 0),
cp AS (SELECT capture_id, idx, ts_ms, accuracy FROM character_params
  WHERE {ONE} AND kind = 'main' AND accuracy > 0),
{CHANGES}
SELECT k.capture_id AS capture_id, k.idx AS idx, k.ts_ms AS ts_ms, k.client_version AS client_version,
  k.zone_id AS zone_id, k.target_id AS target_id, coalesce(n.entity_name, k.target_name) AS mob_name,
  k.message AS message, k.level AS level, k.word AS word, k.evasion AS evasion, k.defense AS defense,
  s.main_level AS recorder_level, s.attack AS attack,
  if(s.ts_ms IS NULL, NULL, k.ts_ms - s.ts_ms) AS attack_age_ms,
  {fresh("s.ts_ms", "g.ts")} AS attack_fresh,
  p.accuracy AS accuracy, if(p.ts_ms IS NULL, NULL, k.ts_ms - p.ts_ms) AS accuracy_age_ms,
  {fresh("p.ts_ms", "g.ts")} AS accuracy_fresh,
  if(accuracy_fresh, multiIf(k.evasion = 'high', p.accuracy + 31, k.evasion = 'neutral',
    p.accuracy - 9, NULL), NULL) AS evasion_lo,
  if(accuracy_fresh, multiIf(k.evasion = 'low', p.accuracy - 10, k.evasion = 'neutral',
    p.accuracy + 30, NULL), NULL) AS evasion_hi,
  if(attack_fresh, multiIf(k.defense = 'high', s.attack + 1, k.defense = 'neutral',
    intDiv(4 * s.attack + 4, 5), NULL), NULL) AS defense_lo,
  if(attack_fresh, multiIf(k.defense = 'low', intDiv(4 * s.attack - 1, 5), k.defense = 'neutral', s.attack,
    NULL), NULL) AS defense_hi
FROM k
ASOF LEFT JOIN st s ON s.capture_id = k.capture_id AND s.idx <= k.idx
ASOF LEFT JOIN cp p ON p.capture_id = k.capture_id AND p.idx <= k.idx
ASOF LEFT JOIN chg g ON g.capture_id = k.capture_id AND g.ts <= k.ts_ms
ASOF LEFT JOIN {NAMES} n ON n.capture_id = k.capture_id AND n.entity_id = k.target_id AND n.idx <= k.idx
"""


class CheckResults(Derived):
    name = "check_results"
    version = 1
    doc = "Each /check reply with the recorder's accuracy and attack then, and the bounds it sets."
    reads = frozenset({"decode", "checks", "character", "effects", "entity_changes"})
    order = "zone_id, mob_name, level, ts_ms"  # a mob page reads its mob's rows
    sql = SQL
    tables = (
        Table(
            "check_results",
            "One row per /check reply to the recorder (checks), with its main-hand accuracy from the last"
            " /checkparam and its attack from the last status update (0x061), each fresh when no gear"
            " change (0x050) and no effect gained or lost came between that reading and the check. The"
            " bounds follow BG Wiki: low evasion when ACC >= EVA + 10, high when ACC < EVA - 30, read"
            " before level correction; high defense below ATT/DEF 1, low above 1.25. They are empty when"
            " the reading was stale. A mob's evasion is the intersection of its checks' bounds at one level.",
            (
                Column("zone_id", None, "The zone."),
                Column("target_id", None, "The mob checked."),
                Column("mob_name", None, "The mob's name as the client spells it, as the bestiary's."),
                Column("message", None, "The reply: 170 to 178, or 249 impossible to gauge."),
                Column("level", None, "The mob's level, as the reply gives it."),
                Column("word", None, "The message naming how tough it seems against the recorder's level."),
                Column("evasion", None, "Its evasion tier: high, neutral, or low."),
                Column("defense", None, "Its defense tier: high, neutral, or low."),
                Column("recorder_level", None, "The recorder's main job level then."),
                Column("attack", None, "The recorder's attack from its last 0x061."),
                Column("attack_age_ms", None, "How long before the check that 0x061 came."),
                Column("attack_fresh", None, "Whether no gear or effect change came since that 0x061."),
                Column("accuracy", None, "The recorder's main-hand accuracy from its last /checkparam."),
                Column("accuracy_age_ms", None, "How long before the check that /checkparam came."),
                Column("accuracy_fresh", None, "Whether no gear or effect change came since it."),
                Column("evasion_lo", None, "The least evasion the reply allows, from fresh accuracy."),
                Column("evasion_hi", None, "The most evasion the reply allows."),
                Column("defense_lo", None, "The least defense the reply allows, from fresh attack."),
                Column("defense_hi", None, "The most defense the reply allows."),
            ),
        ),
    )
