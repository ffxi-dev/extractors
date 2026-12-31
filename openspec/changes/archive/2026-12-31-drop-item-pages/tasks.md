# Tasks

- [x] 1.1 `items.sql` and `item_sources.sql` go; the page tests read the `item_sources` view. Verify `tests/pages/test_page_bestiary.py`
- [x] 2.1 On prod (2026-12-31, Scholar at v2.25.0, scholar#442): the item page answers from the kept table in 40 ms and 10.5 MiB per load, against the 9.69 s and 291 MiB the view cost over the 7 days before (2,626 loads, 25,458 s of ClickHouse time)
