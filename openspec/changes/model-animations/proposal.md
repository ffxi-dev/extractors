# Proposal

## Why

Agents keep asking which model plays which animation, and each writes the same join of `actions` to `entity_looks` by hand: in one week of Scholar's query log, 64 such queries read over 1 GB each, and many forgot `resend`, so their counts were inflated. The question deserves a precomputed answer with the counting done right once.

## What Changes

- A derived fact, `model_actions`: each capture's actions (resends left out) grouped by zone, the actor's model and SubKind at the action's packet, `actor_is_mob`, category, and animation, counted, with the first action's packet as the row's proof.
- A view, `model_animations`: those rows summed across every capture but the Flagged, with how many captures hold each combination, the zones it was seen in, and a sample `lens_url` and `replay_url`.
- `actions.resend`'s column note says to filter `resend = 0` before counting, in the words Scholar's answers now use.

## Impact

- `ffxi_extractors/facts/model_actions.py` (new), `ffxi_extractors/facts/views.py`, `ffxi_extractors/facts/__init__.py`, `ffxi_extractors/extractors/battle/actions.py` (doc only), `tests/facts/test_model_actions.py`, `tests/test_expected.py`.
- No existing unit's output changes; `model_actions` is new at version 1. Scholar runs it over the archive when it moves its tag.
