from ffxi_extractors.extract import ONE, Column, Derived, Table

# Each capture's actions grouped by the actor's model and the action's shape: which model played which
# animation, in which category, how often. The actor's model is its look state at the action's packet.
SQL = f"""
WITH
l AS (SELECT capture_id, entity_id, idx, model_id, sub_kind FROM entity_looks WHERE {ONE}),
a AS (SELECT capture_id, idx, ts_ms, client_version, zone_id, actor_id, actor_is_mob, category, animation
  FROM actions WHERE {ONE} AND NOT resend)
SELECT a.capture_id AS capture_id, min(a.idx) AS idx, min(a.ts_ms) AS ts_ms,
  any(a.client_version) AS client_version, a.zone_id AS zone_id, l.model_id AS model,
  l.sub_kind AS sub_kind, a.actor_is_mob AS actor_is_mob, a.category AS category,
  a.animation AS animation, count() AS n
FROM a
ASOF LEFT JOIN l ON l.capture_id = a.capture_id AND l.entity_id = a.actor_id AND l.idx <= a.idx
GROUP BY a.capture_id, a.zone_id, l.model_id, l.sub_kind, a.actor_is_mob, a.category, a.animation
"""


class ModelActions(Derived):
    name = "model_actions"
    version = 1
    doc = "Each capture's actions by the actor's model, category, and animation, counted; resends left out."
    reads = frozenset({"actions", "looks"})
    order = "model, category, animation"  # model_animations reads a model's rows across every capture
    sql = SQL
    tables = (
        Table(
            "model_actions",
            "One row per capture, zone, actor model, and action shape: the actions (resends left out) that"
            " share them, counted. The actor's model and sub_kind are its look state (entity_looks) at the"
            " action's packet. model_animations sums these across captures: ask it which models play an"
            " animation, rather than joining actions to entity_looks by hand.",
            (
                Column("zone_id", None, "The zone."),
                Column(
                    "model",
                    None,
                    "The actor's model at the action, as entity_looks last sent it; none for a humanoid"
                    " look (sub_kind 1 or 7) or an actor no update described.",
                ),
                Column(
                    "sub_kind",
                    None,
                    "The actor's SubKind at the action: 0 a model, 1 or 7 a humanoid look, 2 to 4 a door;"
                    " none for an actor no update described.",
                ),
                Column("actor_is_mob", None, "Whether the actor is one of the zone's own NPCs or mobs."),
                Column("category", None, "The action's category, as in actions."),
                Column("animation", None, "The action's animation, as in actions."),
                Column("n", None, "How many actions these are. idx is the first's packet."),
            ),
        ),
    )
