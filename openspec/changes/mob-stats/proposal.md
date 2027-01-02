# Proposal

## Why

The owner wants estimated mob stats on Scholar's mob pages, from the inverse solves a retail research
guide runs on controlled logs: evasion from /check and hit rate, AGI from crit rate, attack from incoming
melee, INT/MND/CHR from magic damage, MDB from Quick Draw. Research on the archive (Scholar's
mob-stats research report, 2027-01-01) found which of these uncontrolled play supports: exact bounds from
/check, statistical ranges for EVA, AGI and attack, exact INT/MND/CHR only where a group holds several
stat values on one mob. VIT, ranged DEF, STR and intrinsic DMG stay out: the archive cannot support them.

Two facts drive the design. The recorder's stats come as snapshots (0x061, /checkparam) that gear swaps
and effects outdate: 0x061 often comes many seconds after a swap, so about 20% of hits on the recorder
carry a stale defense. And /check replies already name the mob's evasion and defense tiers in their
message id, which no table kept.

## What Changes

- New extractor `checks`: each /check reply to the character (0x029 170 to 178, 249), with the level,
  the difficulty word, and the evasion and defense tiers its message names.
- New module `facts/freshness.py`: when the recorder's stats last changed (a real gear change, an effect
  gained or lost), so a fact can mark a snapshot fresh or stale.
- New derived fact `check_results`: each check with the recorder's attack (0x061) and main-hand accuracy
  (/checkparam) then, their age and freshness, and the evasion and defense bounds the reply sets.
- Later in this change: `melee` gains freshness columns; a `magic_casts` fact (Blue Magic and elemental
  nukes, Quick Draw style); a shared solver `mobstats.fill` writing one row per mob, level, stat and
  method with a label, assumptions and proofs; a page query for the mob page's Estimated stats block; a
  wanted list of captures that would settle a stat.

## Impact

- `extractors/battle/checks.py`, `rust/extractors/checks`, `facts/freshness.py`, `facts/checks.py`; pins
  gain `checks` and `check_results`.
- Scholar installs each release; the new units run over the archive on their own versions.
