"""When the recorder's stats last changed, so a fact can tell whether a stat snapshot still stood at an
event. 0x061 and a /checkparam reply each read the stats once; gear swaps (0x050) and effects gained or
lost since then change them without a new reading, and 0x061 often comes many seconds after a swap.

CHANGES is a CTE, `chg`, of (capture_id, ts): each real gear change (a slot now holding another item than
its last 0x050 said, or the first 0x050 of a slot), each effect gained, and each effect lost other than
to its own renewal. A fact joins it ASOF on ts <= the event's time: the snapshot is fresh when no change
came after it (FRESH)."""

from ffxi_extractors.extract import ONE

CHANGES = f"""
chg AS (
  SELECT capture_id, ts_ms AS ts FROM (
    SELECT capture_id, ts_ms, if(item_index = 0, 0, coalesce(item_id, 0)) AS held,
      row_number() OVER w AS n,
      lagInFrame(if(item_index = 0, 0, coalesce(item_id, 0)), 1, -1) OVER w AS before
    FROM character_gear WHERE {ONE}
    WINDOW w AS (PARTITION BY capture_id, slot ORDER BY idx ROWS BETWEEN 1 PRECEDING AND CURRENT ROW))
  WHERE n = 1 OR held != before
  UNION ALL
  SELECT capture_id, ts_ms FROM effects WHERE {ONE} AND NOT coalesce(renewed, false)
  UNION ALL
  SELECT e.capture_id, e.ended_ms FROM (SELECT capture_id, status_id, ended_ms FROM effects
    WHERE {ONE} AND ended_ms IS NOT NULL) e
  LEFT ANTI JOIN (SELECT capture_id, status_id, ts_ms FROM effects WHERE {ONE} AND coalesce(renewed, false)) r
    ON r.capture_id = e.capture_id AND r.status_id = e.status_id AND r.ts_ms = e.ended_ms)"""


def fresh(snapshot_ts: str, change_ts: str) -> str:
    """Whether a snapshot taken at snapshot_ts still stood, given the last change at or before the event."""
    return f"({snapshot_ts} IS NOT NULL AND ({change_ts} IS NULL OR {change_ts} <= {snapshot_ts}))"
