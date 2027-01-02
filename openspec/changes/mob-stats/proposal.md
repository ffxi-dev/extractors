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
- `melee` v2: the recorder's hand accuracy, DEX, checked defense, the target's name and level, whether
  each reading still stood, and whether a damage cut or crit effect was on.
- New solver `mobstats.fill` (the package `mobstats`), generalizing quickdraw.fill: evasion and defense
  from /check, evasion from hit rate, AGI from crit rate, attack bounds from hits taken, MDB from Quick
  Draw, and INT, MND, CHR from Blue Magic, into `mob_stats` with a label, bar, assumptions and proofs,
  and `mob_stats_wanted`, the captures that would settle a stat.
- New derived fact `magic_casts`: each Blue Magic and elemental damage spell on a mob with the recorder's
  INT, MND, CHR, freshness, outfit, day, weather, and watched Magic Atk. Bonus effects.
- New page queries `bestiary_stats` (a mob's rows and wants) and `stats_wanted` (the Wanted page's list).

## Impact

- `extractors/battle/checks.py`, `rust/extractors/checks`, `facts/freshness.py`, `facts/checks.py`,
  `facts/melee.py`, `facts/magic.py`, `mobstats/`, `store.py` (mob_stats, mob_stats_wanted, swap),
  `sql/pages/bestiary_stats.sql`, `sql/pages/stats_wanted.sql`; pins gain `checks`, `check_results`,
  `magic_casts`, and `melee` v2.
- Scholar installs each release; the new units run over the archive on their own versions.
