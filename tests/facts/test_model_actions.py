"""model_actions: each capture's actions by the actor's model and animation, and the view across captures."""

from fill import put, records

from ffxi_extractors.index import run

ME = 0x0001_0001
MOB = 0x01000000 | (0x0A3 << 12) | 0x010
ZONE = 0x0A3


def looks(capture: str, idx: int, entity: int, model: int | None, sub_kind: int) -> dict:
    return {
        "capture_id": capture,
        "idx": idx,
        "entity_id": entity,
        "zone_id": ZONE,
        "sub_kind": sub_kind,
        "model_id": model,
    }


def action(capture: str, idx: int, actor: int, mob: bool, category: int, anim: int, resend=False) -> dict:
    return {
        "capture_id": capture,
        "idx": idx,
        "ts_ms": idx * 1000,
        "actor_id": actor,
        "actor_is_mob": mob,
        "category": category,
        "animation": anim,
        "resend": resend,
        "zone_id": ZONE,
    }


def test_actions_count_under_the_model_in_force_at_their_packet(con):
    put(con, "captures", [{"capture_id": "h", "client_version": "", "retail": True, "packets": 0}])
    # The mob is model 1796 from packet 1, 1797 from packet 50; the recorder is a humanoid look.
    put(
        con,
        "entity_looks",
        [looks("h", 1, MOB, 1796, 0), looks("h", 50, MOB, 1797, 0), looks("h", 2, ME, None, 1)],
    )
    put(
        con,
        "actions",
        [
            action("h", 0, MOB, True, 11, 648),  # before any look: no model
            action("h", 10, MOB, True, 11, 648),
            action("h", 20, MOB, True, 11, 648),
            action("h", 21, MOB, True, 11, 648, resend=True),  # a resend, not a third use
            action("h", 60, MOB, True, 11, 648),  # after the model change
            action("h", 30, ME, False, 1, 0),  # the recorder's swing
        ],
    )
    run(con, None, "h", units={"model_actions"})
    got = records(con, "SELECT * FROM model_actions ORDER BY category, model, idx")
    keys = ("model", "sub_kind", "actor_is_mob", "category", "animation", "n")
    assert [tuple(r[k] for k in keys) for r in got] == [
        (None, 1, False, 1, 0, 1),
        (1796, 0, True, 11, 648, 2),
        (1797, 0, True, 11, 648, 1),
        (None, None, True, 11, 648, 1),
    ]
    first = next(r for r in got if r["model"] == 1796)
    assert (first["idx"], first["ts_ms"]) == (10, 10000)


def test_the_view_sums_across_captures_and_proves_each_row(con):
    for capture in ("h", "i", "f"):
        put(con, "captures", [{"capture_id": capture, "client_version": "", "retail": True, "packets": 0}])
        put(con, "entity_looks", [looks(capture, 1, MOB, 1796, 0)])
        uses = [action(capture, 10, MOB, True, 11, 648), action(capture, 20, MOB, True, 11, 648)]
        put(con, "actions", uses)
        run(con, None, capture, units={"model_actions"})
    put(con, "capture_trust", [{"capture_id": "f", "trust": "flagged", "at": 0}])
    got = records(con, "SELECT * FROM model_animations WHERE model = 1796")
    assert len(got) == 1
    r = got[0]
    assert (r["n"], r["captures"], r["zones"]) == (4, 2, [ZONE])  # the flagged capture's rows left out
    assert r["lens_url"] == "https://lens.sruon.dev/c/h#packet=10"
    assert r["replay_url"] == "https://mogsafe.sruon.dev/captures/h#at=5000"
