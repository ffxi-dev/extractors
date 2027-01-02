# Design

## /check

A /check reply (0x029) carries the mob's level in Data and a difficulty word in Data2; its message id
names the tiers (the client's battle messages):

| message | evasion | defense |
|---|---|---|
| 170, 171, 172 | high | high, neutral, low |
| 173, 174, 175 | neutral | high, neutral, low |
| 176, 177, 178 | low | high, neutral, low |

249 is "impossible to gauge" and names nothing. `levels` reads the same replies but keeps only a level
that changed, so repeated checks were lost.

Bounds (BG Wiki, Accuracy): low evasion when ACC >= EVA + 10, high when ACC < EVA - 30. FFO puts each
edge one point over (low when ACC - 10 > EVA, high when ACC + 30 <= EVA), a constant offset both ends
share, so the bounds' width and their agreement across checks do not depend on which wiki is right; the
level is read before level correction (FFO ++). Defense (BG Wiki, pDIF): high below ATT/DEF 1, low above
1.25, confirmed by neither wiki, so a defense bound is labelled a bound, never a fit.

ACC is the main hand's from the last /checkparam (0x029 712), ATT the last 0x061's.

## Freshness

A stat snapshot (0x061, /checkparam) stands until the recorder's stats change. A change is a real gear
change (a slot holding another item than its last 0x050 said, the first 0x050 of a slot included), an
effect gained (`effects`, not renewals), or an effect lost other than to its own renewal. Effects that
change none of the readings (sleep, poison, Haste, Blink, Copy Image, Regen, Refresh, Shell, Stoneskin,
Phalanx, Magic Def. Down, and a few more; `freshness.INERT`) do not count: without that list Haste and Copy
Image coming and going left 125 of 1,102 of one capture's swings (BlL6fQIYtr7c) with a fresh 0x061. A
snapshot is fresh at an event when no change lies between it and the event, by time.

## The solver

`mobstats.fill` generalizes `quickdraw.fill`: each method module (`checks`, `hitrate`, `crits`,
`attack`, `mdb`) reads its samples in one SQL over the archive, fits the mob's value over integers, and
returns rows; `fill` writes `mob_stats` and the wanted list whole, by exchange. Scholar runs it after
`quickdraw.fill`, whose table it reads.

- Labels: exact fit (one integer fits every sample: /check edges that meet, Quick Draw), model fit (one
  integer under a model's assumptions: the magic fits, later), statistical range (a 1.92 log-likelihood
  interval: hit rate, crit rate), bound (limits only: defense, attack, any fit open on one side).
- Bars: 1 reply, 500 swings, 500 landed swings, 100 hits taken in the curves' ratios, 3 stat values, 2
  exact Quick Draw shots. A row below its bar is written with sufficient false, so a page can say
  insufficient data and the wanted list can name what would close it. A row past its bar with any limit
  stands, open on one side or not: on prod a bar-only rule left Raubahn's AGI (1,597 landed swings, at
  most 130) reading insufficient data. The wanted list asks for the samples that would close its other
  side.
- Hit rate: BG's formula, cap read as 95 for both hands (a one-handed main hand's 99 only widens a bound
  there). Swings with the mob above the recorder are a method of their own, hit_rate_lc, at BG's -2% a
  level: no wiki lists every zone without correction in a form to load, and LSB's list is not evidence.
- Crit rate: BG's dDEX table; the recorder's baseline (5% natural, merits, gear) is unknown, so each
  recorder and job has its own, profiled over 5% to 15%. Without dDEX values on both sides of the ramp the
  interval stays open or wide, and the row is a bound.
- Attack: for a candidate attack, each VIT group needs one base damage whose floor and ceiling at every
  defense hold its least and greatest hit. Rows outside the ratios 0.8 to 1.75 cannot argue; a candidate
  is judged only when 80% or more of the hits (and 30 at least) lie inside. Monster fSTR is not modeled:
  the guide's table is LSB's, not evidence.

## Blue Magic below 99

The archive holds no level 99 BLU casting Eyes On Me, Mind Blast, or Cursed Sphere at two stat values on
one mob: every such series is level 75. The guide's model has no level constant on the stat term, which
fits its level 99 casts; FFO's 属性攻撃系青魔法 gives one (0.83 at 75). Under 99 the fit tries it from
0.5 to 1 as one more unknown per group, which widens the range rather than guessing a table.

## Implementation Notes

- The tiers come from the Rust extractor; the recorder context is SQL, as quickdraw_shots does, so the
  freshness rule lives once and later facts share it.
- Damage cuts and crit effects are a running count of watched effects per capture, joined ASOF, not a
  range join: a rebuild runs melee over every capture at once.
