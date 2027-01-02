# Spec Delta

## ADDED Requirements

### Requirement: Each /check reply is recorded with its tiers
The checks extractor SHALL record each /check reply to the character (0x029 170 to 178 and 249, resend
copies skipped): the mob, its level (none for 249), the difficulty word, and the evasion and defense
tiers (high, neutral, low) the message id names.

#### Scenario: A low evasion reply
- **WHEN** the character checks a mob and the reply's message is 177
- **THEN** the row's evasion is low and its defense neutral

#### Scenario: Another player's check
- **WHEN** a party member checks a mob
- **THEN** no row is written

### Requirement: A check carries the recorder's readings and the bounds they set
The check_results fact SHALL give each check the recorder's attack from its last 0x061 and main-hand
accuracy from its last /checkparam, each with its age and whether no real gear change and no effect
gained or lost came between the reading and the check. From fresh readings only it SHALL give the
evasion bounds (low when ACC >= EVA + 10, high when ACC < EVA - 30) and the defense bounds (high below
ATT/DEF 1, low above 1.25).

#### Scenario: A neutral evasion reply
- **WHEN** a fresh accuracy of 286 checks neither high nor low evasion
- **THEN** the evasion bounds are 277 to 316

#### Scenario: A swap between the reading and the check
- **WHEN** a slot changes item after the last /checkparam and before the check
- **THEN** the accuracy is stale and the row has no evasion bounds

### Requirement: Melee swings carry the recorder's readings and whether they stood
The melee fact SHALL give each swing the target's name and, for the recorder's own swings, the target's
level, the hand's accuracy from the last /checkparam, the DEX from the last 0x061, and whether a crit
effect was on; for swings at the recorder, the defense from a /checkparam that still stood and whether a
damage cut (Stoneskin, Phalanx, Sentinel, Invincible, Perfect Defense, Rampart) was on; and whether the
last 0x061 and /checkparam still stood (freshness.py).

#### Scenario: A buff after the reading
- **WHEN** Sneak Attack lands after the last /checkparam and 0x061
- **THEN** the swing's accuracy and DEX are stale and crit_boosted is true

### Requirement: Mob stats are estimated by method, with a label, a bar, and assumptions
mobstats.fill SHALL write mob_stats whole: one row per zone, mob name, level, stat, and method, with a
label (exact fit, model fit, statistical range, bound), the estimate or range, the samples and captures,
the bar a page needs, what it assumes, and up to 3 Lens proofs. Methods: evasion and defense from fresh
/check bounds (evasion exact where they meet; defense a bound); evasion from hit rate at fresh accuracy
by binomial likelihood, the mob above the recorder under BG's -2% a level as its own method; AGI from
crit rate at fresh DEX, each recorder's baseline 5% to 15% profiled out, crit-raising jobs and effects
left out; attack bounded by hits taken under the monster pDIF curves with one unknown base per VIT;
MDB from quickdraw_mdb. No method SHALL infer a job, rank, or species, nor estimate VIT, ranged defense,
STR, or intrinsic damage. A row reaches its bar when its samples do and it sets any limit: a bound open
on one side stands. mob_stats_wanted SHALL hold the research's standing captures, each row with half
its bar or more whose samples fall short of it, and each row past its bar bounded on one side only.

#### Scenario: A Fomor's check edges
- **WHEN** a fresh neutral reply at accuracy 286 and a fresh high reply at 285 check one mob
- **THEN** its evasion is 316, an exact fit

#### Scenario: Raubahn's swings
- **WHEN** 430 swings at accuracy 371 land 381 and 45 at 368 land 41, the recorder at 75 and the mob at 80
- **THEN** the hit_rate_lc row reads 322, 318 to 328, a statistical range under the bar of 500

#### Scenario: Swings at the cap
- **WHEN** 600 swings at a high accuracy land 598
- **THEN** the hit_rate row bounds evasion above only, reaches its bar, and the wanted list asks for
  swings at another accuracy

#### Scenario: A hit no attack allows
- **WHEN** one hit is below every floor the attacks that hold the other hits allow
- **THEN** the attack row has no range and says no attack fits every hit

### Requirement: A mob page reads its estimated stats
The bestiary_stats page query SHALL answer a mob's mob_stats rows and its mob_stats_wanted rows; the
stats_wanted query SHALL answer every mob_stats_wanted row, the research's standing list first, then the
mobs nearest their bar, with the zone's name.

#### Scenario: A row under its bar
- **WHEN** a mob's evasion row has 475 of 500 swings
- **THEN** it comes with sufficient false, for the page to say insufficient data

### Requirement: Magic damage is recorded with the recorder's stats
The magic_casts fact SHALL record each Blue Magic or elemental magic damage result on a mob (messages 2,
252, 264), by anyone in view, with, on the recorder's casts, its job, INT, MND, and CHR from the last
0x061 and whether they stood, the time of its last real gear change (the outfit), the zone's weather,
the Vana'diel day, and its active watched Magic Atk. Bonus effects.

#### Scenario: A buff after the reading
- **WHEN** Magic Atk. Boost lands after the last 0x061 and before a cast
- **THEN** the cast's stats are stale and mab_buffs names 190

### Requirement: INT, MND, and CHR come from Blue Magic with K unknown
mobstats SHALL fit a mob's INT, MND, or CHR from a BLU's unresisted Eyes On Me, Mind Blast, or Cursed
Sphere under the research guide's model, K one unknown per caster, spell, mob, and outfit, and under
level 99 FFO's level constant on the stat term one more unknown tried from 0.5 to 1, each
stat value's greatest damage of 2 casts or more taken as unresisted, casts a day or weather could raise
left out. It SHALL keep every enemy stat for which one K explains every value exactly, labelled a model
fit once closed, and say when the values that fit are not contiguous.

#### Scenario: The guide's Alexander series
- **WHEN** the guide's Mind Blast, Cursed Sphere, and Eyes On Me series are cast twice at each value
- **THEN** MND 82, INT 55, and CHR 82 each lie within their rows' ranges, INT 53 to 56
