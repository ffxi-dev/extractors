# Proposal

## Why

Every load of Mogsafe's item page ran `item_sources(item = N)` over the whole archive: about 9.7 s and 1.6 GB read each, 25,446 s of ClickHouse time over six days, and the Items list's `item_sources(item = 0)` costs the same. Scholar will keep the view's rows in a table its indexer refreshes and serve both pages from it, the way `capture_pages` already serves the capture view. The pages' queries move to Scholar with the kept table; the view stays, as the computation Scholar's refresh reads.

## What Changes

- `sql/pages/items.sql` and `sql/pages/item_sources.sql` go; Scholar defines both queries over its kept table in the release that moves its tag (Scholar change `item-sources-kept`).
- The page tests that read them check the `item_sources` view directly instead.

## Impact

- `ffxi_extractors/sql/pages/items.sql`, `ffxi_extractors/sql/pages/item_sources.sql` (removed), `tests/pages/test_page_bestiary.py`.
- No unit's output changes; no version bump. Scholar must gain its own `items` and `item_sources` queries before this release reaches it, or those pages 404.
