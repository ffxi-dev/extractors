"""Each extractor's and derived fact's output on the fixtures is pinned to its version: change the output
without bumping the version and this fails, so Scholar never skips a re-run it needed. After a bump, write
the new expected output with BLESS=1 and commit it."""

import collections
import hashlib
import json
import os
from pathlib import Path

import extractors_rs
import pytest
from conftest import CAPTAIN, DATA, MEMORIA, SESSION, database, drop
from fill import records

from ffxi_extractors.extractors import ALL
from ffxi_extractors.facts import DERIVED
from ffxi_extractors.index import run

EXPECTED = Path(__file__).parent / "expected"
# The two fixtures, then small public Mogsafe captures by id, each for tables the two leave empty.
COVER = (
    "FavAmKXvF-UU",  # synths, recipes
    "IsLz0pUObRVv",  # steals
    "K7OMAr1H_RvA",  # level_changes
    "KyXzQfqWdANT",  # battlefields, character_params, npc_events, npc_trades, trades
    "YXIPfxMfkyHC",  # fishing, obtained, shop_items, shop_actions, npc_shops
    "frmSGEVTM7gK",  # keyitems, registrations
    "hVXwkR1mvjaE",  # defeats
    "olmBrnSZGz49",  # log_changes
    "uL6HBRU0q4Yi",  # digs
    "PWEENJRddR1j",  # quickdraw_shots
    "REKHtyr36p1K",  # soul_plates, trapped on camera
    "rjBCnJNPPbJJ",  # soul_reflectors, soul_readings
    "RpzlAK1broNC",  # checks, check_results
)
CAPTURES = ((MEMORIA, "m"), (CAPTAIN, "c"), *((DATA / f"{cid}.xicap", cid) for cid in COVER))
# A derived fact's rows, in a fixed order.
ORDER = {
    "named_entities": "entity_id, idx",
    "bestiary_fights": "idx, mob_id",
    "bestiary_mobs": "zone_id, mob_name, model",
    "melee": "idx, target_id, swing",
    "tp_uses": "idx",
    "steals": "idx",
    "mob_events": "idx",
    "exp_kills": "idx",
    "bestiary_looks": "idx",
    "aggro": "idx",
    "aggro_passes": "idx, mob_id",
    "model_actions": "zone_id, model, sub_kind, actor_is_mob, category, animation",
    "npc_events": "idx",
    "npc_trades": "idx",
    "npc_shops": "idx, item_id, price",
    "recipes": "crystal_id, ingredients",
    "soul_readings": "kind, idx",
    "capture_finds": "kind, zone_id, subject, thing, fight_key",
    "quickdraw_shots": "idx, target_id",
    "check_results": "idx",
    "magic_casts": "idx, target_id",
}
# bestiary_mobs holds aggregate states: compare what they finalise to.
KEY = "zone_id, mob_name, model, capture_id"
FINAL = {"bestiary_mobs": f"{KEY}, * EXCEPT ({KEY}, at) APPLY finalizeAggregation"}


@pytest.fixture(scope="module")
def indexed():
    """Every capture the pins cover, indexed once."""
    name = SESSION + "_pins"
    c = database(name)
    for path, cid in CAPTURES:
        run(c, path, cid)
    yield c
    c.close()
    drop(name)


@pytest.fixture(scope="module")
def walked():
    """Each extractor's tables by capture, from one walk of each capture with every extractor."""
    out = {}
    for path, cid in CAPTURES:
        tables = extractors_rs.run(str(path), cid, [x.name for x in ALL])
        for x in ALL:
            out[cid, x.name] = {t.name: tables[t.name].to_pylist() for t in x.tables}
    return out


def digest(x, con, walked) -> dict:
    out = {}
    for _, cid in CAPTURES:
        if x in DERIVED:
            table = x.tables[0].name
            cols = FINAL.get(table, "*")
            where = f"capture_id = '{cid}' ORDER BY {ORDER[table]}"
            rows = records(con, f"SELECT {cols} FROM {table} WHERE {where}")
            tables = {table: rows}
        else:
            tables = walked[cid, x.name]
        for name, rows in tables.items():
            data = json.dumps(rows, sort_keys=True, default=str).encode()
            out[f"{cid}/{name}"] = {"rows": len(rows), "sha256": hashlib.sha256(data).hexdigest()}
    return out


@pytest.mark.parametrize("x", (*ALL, *DERIVED), ids=lambda x: x.name)
def test_output_matches_its_version(x, indexed, walked):
    path = EXPECTED / f"{x.name}-v{x.version}.json"
    got = digest(x, indexed, walked)
    if os.environ.get("BLESS"):
        EXPECTED.mkdir(exist_ok=True)
        path.write_text(json.dumps(got, indent=2, sort_keys=True) + "\n")
    assert path.exists(), f"no expected output for {x.name} v{x.version}: run with BLESS=1"
    assert json.loads(path.read_text()) == got, f"{x.name}'s output changed: bump its version"


def test_every_pin_is_of_a_unit_at_its_version():
    """A pin left behind by a bump would still pass, and say nothing: each file names a unit as it is now."""
    want = {f"{x.name}-v{x.version}.json" for x in (*ALL, *DERIVED)}
    assert {p.name for p in EXPECTED.glob("*.json")} == want


def test_every_table_has_rows_in_its_pin():
    """A table empty on every capture pins nothing: its unit could change what it writes and still pass."""
    empty = []
    for path in sorted(EXPECTED.glob("*.json")):
        rows = collections.Counter()
        for key, got in json.loads(path.read_text()).items():
            rows[key.rsplit("/", 1)[1]] += got["rows"]
        empty += [f"{path.stem}: {table}" for table, n in rows.items() if not n]
    assert not empty, "add a small public capture that fills them to COVER"
