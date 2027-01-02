"""When the recorder's stats last changed, so a fact can tell whether a stat snapshot still stood at an
event. 0x061 and a /checkparam reply each read the stats once; gear swaps (0x050) and effects gained or
lost since then change them without a new reading, and 0x061 often comes many seconds after a swap.

CHANGES is two CTEs of (capture_id, ts): `gch`, each real gear change (a slot now holding another item
than its last 0x050 said, or the first 0x050 of a slot), and `chg`, those and each effect gained or lost
other than to its own renewal, INERT ones aside. A fact joins one ASOF on ts <= the event's time: the
snapshot is fresh when no change came after it (fresh), and gch's last change names the outfit worn."""

from ffxi_extractors.extract import ONE

# Effects that change none of the readings (STR to CHR, accuracy, attack, defense, evasion), so they do not
# outdate one (client status ids): sleep 2 and 19, poison 3, paralysis 4, silence 6, petrification 7 and 18,
# stun 10, bind 11, weight 12, slow 13, charm 14 and 17, doom 15, amnesia 16, terror 28, mute 29, Haste 33,
# Blink 36, Stoneskin 37, Shell 41, Regen 42, Refresh 43, Copy Image 66 and 444 to 446, Invisible 69,
# Deodorize 70, Sneak 71, Reraise 113, Phalanx 116, Magic Def. Down 167, Lullaby 193, Multi Strikes 432.
# In captures with frequent /checkparam, Haste, Copy Image, and Magic Def. Down came and went most.
INERT = (2, 3, 4, 6, 7, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 28, 29, 33, 36, 37, 41, 42, 43, 66, 69, 70,
         71, 113, 116, 167, 193, 432, 444, 445, 446)  # fmt: skip

CHANGES = f"""
gch AS (
  SELECT capture_id, ts_ms AS ts FROM (
    SELECT capture_id, ts_ms, if(item_index = 0, 0, coalesce(item_id, 0)) AS held,
      row_number() OVER w AS n,
      lagInFrame(if(item_index = 0, 0, coalesce(item_id, 0)), 1, -1) OVER w AS before
    FROM character_gear WHERE {ONE}
    WINDOW w AS (PARTITION BY capture_id, slot ORDER BY idx ROWS BETWEEN 1 PRECEDING AND CURRENT ROW))
  WHERE n = 1 OR held != before),
chg AS (
  SELECT capture_id, ts FROM gch
  UNION ALL
  SELECT capture_id, ts_ms FROM effects
  WHERE {ONE} AND NOT coalesce(renewed, false) AND status_id NOT IN {INERT}
  UNION ALL
  SELECT e.capture_id, e.ended_ms FROM (SELECT capture_id, status_id, ended_ms FROM effects
    WHERE {ONE} AND ended_ms IS NOT NULL AND status_id NOT IN {INERT}) e
  LEFT ANTI JOIN (SELECT capture_id, status_id, ts_ms FROM effects WHERE {ONE} AND coalesce(renewed, false)) r
    ON r.capture_id = e.capture_id AND r.status_id = e.status_id AND r.ts_ms = e.ended_ms)"""


def fresh(snapshot_ts: str, change_ts: str) -> str:
    """Whether a snapshot taken at snapshot_ts still stood, given the last change at or before the event."""
    return f"({snapshot_ts} IS NOT NULL AND ({change_ts} IS NULL OR {change_ts} <= {snapshot_ts}))"
