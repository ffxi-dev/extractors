# Spec Delta

## MODIFIED Requirements

### Requirement: The pages' queries across captures are the library's
The library SHALL hold each query a page across captures runs over the derived facts, one file in `sql/pages/` with its blanks as ClickHouse parameters, and the tests that check what it answers. A caller SHALL run a query by its file's name. A page Scholar answers from a table its own indexer keeps SHALL be Scholar's query instead, and the library SHALL hold no page file of that name.

#### Scenario: A change to a derived fact breaks a page
- **WHEN** a change to a derived fact changes what a mob page's query answers
- **THEN** the library's own tests fail, before a release

#### Scenario: The item pages
- **WHEN** Scholar keeps `item_sources(item = 0)`'s rows in a table its indexer refreshes and serves the Items list and the item page from it
- **THEN** the library holds no `items` or `item_sources` page file, and the `item_sources` view stays as the computation the refresh reads
