# Proposal

## Why

The owner wants mob Magic Defense Bonus on Scholar's mob pages. Quick Draw is unresisted magic damage with a known closed form, so a calibrated shooter's shots read a mob's MDB off the archive exactly; the same packets carry Light Shot's sleeps (immunity evidence) and Dark Shot's dispels (which buffs are dispellable). Validated shot by shot in the research that preceded this change: one 2025 shooter's calibration explains 135 of 136 shots exactly, and two shooters five years apart give Tenzen 20 and Ultima 14 both times.

## What Changes

- New derived fact `quickdraw_shots`: one row per Quick Draw result (category 6, action_id 125 to 132, resends skipped), by anyone in view, with the recorder's context at the shot: gun, ammo, main and sub weapon, a hash of the whole outfit, the zone's weather, the Vana'diel day from the packet's time, and the recorder's active Magic Atk. Bonus effects of unknown size (Magic Atk. Boost 190, Wizard's Roll 313, Vorseal 602, Colure Active 612).
- New solver `ffxi_extractors/quickdraw.py` (`fill`), Python not SQL: it groups the recorder's clean damage shots by shooter and outfit, anchors each group's calibration on the damage that is the maximum against at least 3 distinct mobs (mobs other than NMs carry no inherent MDB), and fits each mob's integer MDB. It writes `quickdraw_mdb` (one row per zone and mob: the estimate, the range seen, exact and unexplained counts, shots since the 2025-08-12 patch, an ambiguity flag, proofs) and `quickdraw_fits` (one row per solved shot with element and resist fraction, so per-element resist tiers can be added later without re-solving), both whole, by exchange. Shots under a watched buff, by other players, or in flagged captures stay out.
- New page query `bestiary_quickdraw`: the mdb row, Light Shot's sleeps and no-effects, Dark Shot's dispels by status and its no-effects.
- `bestiary_jobs` gains the `mdb` sign, a weak hint like `two_hour`: the estimate with the jobs whose Magic Defense Bonus trait at the mob's top level gives it (WHM from 10, RDM from 25, RUN from 10, BLU from 50 by set spells; BG Wiki and FFO agree, and both note PLD and NIN lack the trait), only when unambiguous with 2 exact shots or more. An NM's native value can mimic a trait value, so the sign proves nothing.
- Per-element resist tiers are designed for (the element and resist columns above) but not built: the owner held them back for now (too few shots per element).

## Impact

- `facts/quickdraw.py`, `facts/__init__.py`, `quickdraw.py`, `store.py` (two tables in BASE), `sql/pages/bestiary_quickdraw.sql`, `sql/pages/bestiary_jobs.sql`; pins gain `quickdraw_shots`.
- Scholar runs `quickdraw.fill` in its indexer turn and shows the block and the sign on mob pages; no extractor version moved, so a release re-runs only the new fact.
