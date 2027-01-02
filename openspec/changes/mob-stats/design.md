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

## Implementation Notes

- The tiers come from the Rust extractor; the recorder context is SQL, as quickdraw_shots does, so the
  freshness rule lives once and later facts share it.
