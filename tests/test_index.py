import pytest
import xicap
from conftest import CAPTAIN, MEMORIA, rows, value

from ffxi_extractors import store
from ffxi_extractors.decode import DECODER_VERSION
from ffxi_extractors.extractors import ALL
from ffxi_extractors.facts import DERIVED
from ffxi_extractors.index import run, versions

UNITS = {"decode", *(x.name for x in (*ALL, *DERIVED))}


def counts(con, cid=None) -> dict[str, int]:
    """Rows of every table with captures' rows but runs, by table."""
    where = "WHERE capture_id = {c:String}" if cid else ""
    tables = rows(
        con,
        "SELECT t.name FROM system.tables t"
        " JOIN system.columns c ON c.database = t.database AND c.table = t.name"
        " WHERE t.database = currentDatabase() AND t.engine LIKE '%MergeTree' AND c.name = 'capture_id'"
        " AND t.name != 'runs' AND NOT startsWith(t.name, '.')",
    )
    return {t: value(con, f"SELECT count() FROM {t} {where}", {"c": cid} if cid else None) for (t,) in tables}


def test_a_capture_and_its_runs(con):
    got = run(con, MEMORIA, "AIxeAsqgUD5p")
    total = xicap.Reader(str(MEMORIA)).packet_count
    assert value(con, "SELECT packets FROM captures") == total
    assert value(con, "SELECT client_version FROM captures") == "30261006_0"
    assert value(con, "SELECT sum(packets) FROM sizes") == total
    assert set(got) == UNITS
    units = rows(con, "SELECT unit, state, decoder_version FROM runs FINAL ORDER BY unit")
    assert [u[0] for u in units] == sorted(got) and all(u[1] == "done" for u in units)


def test_stubbed_chat_keeps_no_text(con):
    run(con, CAPTAIN, "c")
    # Chat is 0x017: a stubbed packet keeps only its 4-byte header.
    assert rows(con, "SELECT DISTINCT size FROM sizes WHERE direction = 's2c' AND opcode = 23") == [(4,)]


def test_zone_visits_cover_the_capture_from_its_first_zone(con):
    run(con, MEMORIA, "m")
    (first,) = rows(con, "SELECT idx FROM zones")[0]
    assert rows(con, "SELECT idx, zone_id, zoned_in FROM zone_visits") == [(first, 247, True)]


def test_first_ingest_sends_no_delete(con, monkeypatch):
    sent = []
    command = con.command
    monkeypatch.setattr(con, "command", lambda sql, *a, **k: sent.append(sql) or command(sql, *a, **k))
    run(con, MEMORIA, "m")
    assert not [s for s in sent if s.lstrip().upper().startswith("DELETE")]
    run(con, MEMORIA, "m")
    assert [s for s in sent if s.lstrip().upper().startswith("DELETE")], "a rerun clears the first run's rows"


def test_a_delete_clickhouse_lost_is_sent_again(con, monkeypatch):
    """Two DELETEs on a table at once can lose one on ClickHouse 26.8: capture YdhFrV9DRbWo kept two rows in
    captures, and every page query of it failed."""
    run(con, CAPTAIN, "c")
    want = counts(con, "c")
    command, lost = con.command, []

    def lose_first(sql, *a, **k):
        if sql.startswith("DELETE FROM `captures`") and not lost:
            return lost.append(sql)
        return command(sql, *a, **k)

    monkeypatch.setattr(con, "command", lose_first)
    run(con, CAPTAIN, "c")
    assert lost and counts(con, "c") == want


def deletes(con, monkeypatch) -> list[str]:
    """The DELETEs con sends from now on."""
    sent, command = [], con.command
    monkeypatch.setattr(con, "command", lambda sql, *a, **k: sent.append(sql) or command(sql, *a, **k))
    return sent


def deleted(sent) -> list[str]:
    return [s.split("`")[1] for s in sent if s.startswith("DELETE")]


def test_a_unit_whose_last_run_wrote_no_rows_sends_no_delete(con, monkeypatch):
    run(con, CAPTAIN, "c")
    empty = {u for u, n in rows(con, "SELECT unit, rows FROM runs FINAL") if n == 0}
    assert empty, "the captain capture leaves some units without rows"
    want = counts(con, "c")
    sent = deletes(con, monkeypatch)
    run(con, CAPTAIN, "c")
    assert not set(deleted(sent)) & {t for u in empty for t in store.tables_of(u)}
    assert counts(con, "c") == want


def test_begin_many_records_the_attempts_and_leaves_the_rows(con, monkeypatch):
    """begin_many only records the attempts: each capture's run deletes its earlier rows once its new ones
    are in, so the rows stay readable until then."""
    run(con, CAPTAIN, "c")
    run(con, MEMORIA, "m")
    store.begin_many(con, {"new": versions()}, DECODER_VERSION, 1)
    assert not rows(con, "SELECT 1 FROM runs WHERE capture_id = 'new'"), "a capture never run is left alone"
    want = counts(con)
    sent = deletes(con, monkeypatch)
    store.begin_many(con, dict.fromkeys(("c", "m"), versions()), DECODER_VERSION, 1)
    assert not deleted(sent) and counts(con) == want
    held = "SELECT DISTINCT state FROM runs FINAL WHERE coalesce(rows, -1) != 0"
    assert rows(con, held) == [("attempting",)], "each unit that may hold rows, attempting"
    run(con, CAPTAIN, "c")
    run(con, MEMORIA, "m")
    assert counts(con) == want


def test_a_run_stopped_after_begin_many_is_cleared_by_the_next(con, monkeypatch):
    """A run that stops partway leaves its rows beside the earlier ones, attempting; the next run deletes
    both once its own are in."""
    run(con, CAPTAIN, "c")
    want = counts(con, "c")
    store.begin_many(con, {"c": versions()}, DECODER_VERSION, 1)
    insert = store.insert

    def stop(c, table, data):
        insert(c, table, data)
        if table == "action_results":
            raise Lost

    monkeypatch.setattr(store, "insert", stop)
    with pytest.raises(Lost):
        run(con, CAPTAIN, "c")
    monkeypatch.setattr(store, "insert", insert)
    store.begin_many(con, {"c": versions()}, DECODER_VERSION, 1)
    run(con, CAPTAIN, "c")
    assert counts(con, "c") == want


def test_a_rerun_never_leaves_a_table_short(con, monkeypatch):
    """A reader during a re-run sees each table's rows of the capture at least once: a weather copy that
    counted 188,042 starts then fetched 188,039 read while a re-run had deleted a capture's rows and not yet
    written them again."""
    run(con, CAPTAIN, "c")
    want = counts(con, "c")
    short, delete = [], store.delete

    def check(c, table, captures, *bound):
        delete(c, table, captures, *bound)
        got = value(c, f"SELECT count() FROM `{table}` WHERE capture_id = 'c'")
        if got < want[table]:
            short.append((table, got, want[table]))

    monkeypatch.setattr(store, "delete", check)
    run(con, CAPTAIN, "c")
    assert not short
    assert counts(con, "c") == want


def test_a_table_made_before_keeps_its_earlier_rows_below_the_new(con, monkeypatch):
    """A table made without enable_block_number_column holds rows that report their part's first block.
    setup turns it on, and a merge of those rows with a re-run's before its delete keeps the new rows."""
    run(con, CAPTAIN, "c")
    want = counts(con, "c")
    tables = [t for (t,) in rows(con, store.CAPTURE_TABLES)]
    for t in tables:
        con.command(f"ALTER TABLE `{t}` RESET SETTING enable_block_number_column")
    run(con, MEMORIA, "m")  # cleared at begin, as before: the tables do not keep blocks
    store.keep_blocks(con)
    assert not rows(
        con, store.CAPTURE_TABLES + " AND t.engine_full NOT LIKE '%enable_block_number_column = 1%'"
    )
    settle = store.settle

    def merged_first(c, capture_id, units):
        for t in {t for u in units for t in store.tables_of(u)}:
            c.command(f"OPTIMIZE TABLE `{t}` FINAL")
        settle(c, capture_id, units)

    monkeypatch.setattr(store, "settle", merged_first)
    run(con, CAPTAIN, "c")
    assert counts(con, "c") == want


def test_indexing_again_replaces(con):
    run(con, CAPTAIN, "c")
    before = counts(con)
    run(con, CAPTAIN, "c")
    assert counts(con) == before
    assert value(con, "SELECT count() FROM runs FINAL") == len(UNITS)


class Lost(Exception):
    pass


@pytest.mark.parametrize("after", [False, True], ids=["crash between tables", "lost acknowledgement"])
def test_a_rerun_after_a_stop_counts_every_row_once(con, monkeypatch, after):
    """actions writes three tables. Stop after its first insert, with the insert landed or not: the run stays
    attempting, so the next run does it again, and the rerun's delete keeps every count single."""
    run(con, CAPTAIN, "c")
    want = counts(con, "c")
    store.drop(con, "c")
    insert = store.insert

    def stop(c, table, data):
        if table == "action_results":
            if after:
                insert(c, table, data)
            raise Lost
        insert(c, table, data)

    monkeypatch.setattr(store, "insert", stop)
    with pytest.raises(Lost):
        run(con, CAPTAIN, "c")
    assert store.runs(con, "c")[("c", "actions")][2] == "attempting"
    monkeypatch.setattr(store, "insert", insert)
    run(con, CAPTAIN, "c")
    assert counts(con, "c") == want


def test_a_failed_unit_keeps_no_rows_of_the_run_it_failed_in(con, monkeypatch):
    """store.fail after a stop mid-write: the unit's partial rows go, and its run says failed."""
    insert = store.insert

    def stop(c, table, data):
        if table == "action_results":
            raise Lost
        insert(c, table, data)

    monkeypatch.setattr(store, "insert", stop)
    started = 1
    with pytest.raises(Lost):
        run(con, CAPTAIN, "c")
    store.fail(con, "c", {"actions": "5"}, "d", "Lost", started)
    assert counts(con, "c").get("actions", 0) == 0
    assert store.runs(con, "c")[("c", "actions")][2] == "failed"


def test_one_unit_only(con):
    run(con, MEMORIA, "m")
    before = dict(rows(con, "SELECT unit, finished_ms FROM runs FINAL"))
    run(con, MEMORIA, "m", units={"zones"})
    after = dict(rows(con, "SELECT unit, finished_ms FROM runs FINAL"))
    assert {u for u in before if before[u] != after[u]} == {"zones"}


def test_a_derived_unit_alone_reads_no_file(con):
    run(con, CAPTAIN, "c")
    want = value(con, "SELECT count() FROM bestiary_fights")
    assert run(con, None, "c", units={"bestiary"}) == {"bestiary": want}
    assert value(con, "SELECT count() FROM bestiary_fights") == want


def test_kills_alone_equal_a_full_run(con):
    run(con, CAPTAIN, "c")
    full = rows(con, "SELECT * EXCEPT lens_url FROM kills ORDER BY idx, mob_id")
    run(con, CAPTAIN, "c", units={"kills"})
    assert rows(con, "SELECT * EXCEPT lens_url FROM kills ORDER BY idx, mob_id") == full


def test_rows_link_lens_and_the_replay(con):
    run(con, MEMORIA, "m")
    [(idx, ts, lens, replay)] = rows(con, "SELECT idx, ts_ms, lens_url, replay_url FROM zones LIMIT 1")
    assert lens == f"https://lens.sruon.dev/c/m#packet={idx}"
    assert replay == f"https://mogsafe.sruon.dev/captures/m#at={ts - 5000}"
    run(con, CAPTAIN, "c")
    [(f_ts, f_lens, f_replay)] = rows(con, "SELECT ts_ms, lens_url, replay_url FROM bestiary LIMIT 1")
    assert f_lens.startswith("https://lens.sruon.dev/c/c#packet=")
    assert f_replay == f"https://mogsafe.sruon.dev/captures/c#at={f_ts - 5000}"


def test_setup_adds_a_link_a_table_was_made_without(con):
    """replay_url came after the tables: CREATE IF NOT EXISTS leaves an existing table alone, so setup adds
    a missing link column too."""
    run(con, MEMORIA, "m")
    con.command("ALTER TABLE zones DROP COLUMN replay_url")
    store.setup(con)
    assert value(con, "SELECT replay_url LIKE 'https://mogsafe.sruon.dev/captures/m#at=%' FROM zones LIMIT 1")


def test_a_table_made_under_another_order_is_sorted_again_with_its_rows(con):
    """entity_changes was sorted by entity first, so each capture's lookup read every capture's rows: setup
    copies a table made under another ORDER BY into one sorted as the code says, rows and all, once."""
    con.command("DROP TABLE IF EXISTS sorting_probe SYNC")
    con.command("CREATE TABLE sorting_probe (a String, b Int64) ENGINE = MergeTree ORDER BY (b, a)")
    con.command("INSERT INTO sorting_probe VALUES ('x', 2), ('y', 1)")
    for _ in range(2):  # the second call finds it sorted and leaves it
        store._create(con, "sorting_probe", "a String, b Int64", "a, b")
        key = "SELECT sorting_key FROM system.tables WHERE name = 'sorting_probe'"
        assert value(con, key) == "a, b"
        assert rows(con, "SELECT a, b FROM sorting_probe ORDER BY a") == [("x", 2), ("y", 1)]
    leftovers = (
        "SELECT count() FROM system.tables WHERE database = currentDatabase() AND name LIKE 'sorting_probe_%'"
    )
    assert value(con, leftovers) == 0
    con.command("DROP TABLE sorting_probe SYNC")


def test_setup_keeping_a_table_sorted_otherwise_leaves_it_for_the_caller(con):
    """A re-sort copies the whole table, unjournaled, as a process starts: with keep, setup leaves kills
    under its old ORDER BY and sorts() names it, for Scholar's rebuild to copy and swap under its lock
    (vault's release-schema step 2)."""
    run(con, CAPTAIN, "c")
    want = rows(con, "SELECT * EXCEPT lens_url FROM kills ORDER BY idx, mob_id")
    assert want and store.sorts(con) == {}
    store.copy_sorted(con, "kills", "kills_old", "idx", "MergeTree")  # as an older ORDER BY
    con.command("EXCHANGE TABLES kills AND kills_old")
    con.command("DROP TABLE kills_old SYNC")
    order = next(t.order for x in ALL for t in x.tables if t.name == "kills")
    assert store.sorts(con) == {"kills": (order, "MergeTree")}
    store.setup(con, keep=True)
    assert store.sorts(con) == {"kills": (order, "MergeTree")}, "left as it was"
    store.setup(con)
    assert store.sorts(con) == {}
    assert rows(con, "SELECT * EXCEPT lens_url FROM kills ORDER BY idx, mob_id") == want
