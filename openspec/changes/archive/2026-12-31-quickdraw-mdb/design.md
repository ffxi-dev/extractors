# Design

## The formula

damage = floor(floor(floor(S * (1 + F)) * (100 + MAB) / (100 + MDB)) / R)

- S: (gun DMG + bullet DMG) * 2, plus Quick Draw job points and gear (0 to 40 and up), plus Magic
  Damage on the main AND the sub weapon (a Naegling + Rostam shooter carries +434; the sub counting
  is a new result of the research, not on any wiki).
- F: day and weather. The shot's element's day +10%, its weak element's day -10% (fire<-water,
  water<-thunder, thunder<-earth, earth<-wind, wind<-ice, ice<-fire, light<->dark); weather +/-10%
  single, +/-25% double. Each procs at random (about a third of eligible shots), so a shot's F is one
  of {0, day, weather, day+weather}. Day and weather floor BEFORE the MAB step: FFO's order, confirmed
  by 1714 observed where BG's order gives 1716.
- R: resists are exact floored halvings, 1, 2, 4, 8, 16 seen (a level-75 shooter on Khimaira shows
  144/72/36/18/9).
- The Vana'diel day from a Unix time: floor((ts_s - 1009810800) * 25 / 86400) mod 8, days in element
  order fire, earth, water, wind, ice, thunder, light, dark; validated against the damage itself.

## The solver (Python, in the library, per the owner)

Absolute S and MAB are unknowable (augments, job points, roll sizes), but only their product reaches
the damage, so the solver anchors instead of predicting: within one shooter and outfit, the damage that
is the maximum against at least 3 distinct mobs is taken as MDB 0 (BG: enemies carry no inherent Magic
Defense Bonus unless notorious). Every (S, MAB) with floor(S * (100 + MAB) / 100) equal to the anchor
and explaining every anchor-mob shot exactly survives as a calibration; a day or weather variant on an
anchor mob prunes them hard (the 2025 group's three anchor values leave exactly one). Per mob, each
calibration's best MDB is the one explaining the most shots. Agreement is judged across the
calibrations that explain the mob at all (one explaining none of its shots argues against itself, not for
another MDB): a spread of 2 or less among them is calibration slack, folded into lo and hi, while a wider
one (a resisted shot read as more MDB) marks the row ambiguous. Without a day or weather variant the
surviving calibrations' windows drift by a point or two, and a group pinned to one calibration has no
slack at all.

Ties within one calibration: repeated identical values also fit a lower MDB at a deeper resist (five
1040s fit 50 unresisted and -25 at half), so with 2 or more agreeing shots the least-resisted,
least-day-dependent, non-negative reading wins; a single shot's tie stands and marks the mob ambiguous
(one 780 is MDB 0 at half or 100 full).

The estimate is one value; lo and hi span every shot's own fit, since a mob's MDB can move mid-fight
(Hades 42 and 22, Omega 14 to 20). Shots no MDB explains are counted as unexplained (damage taken
reduction, Magic Def. Down someone landed). Since the 2025-08-12 version update Quick Draw obeys a
mob's damage taken reduction ("fixed: Quick Draw is not affected by monsters' damage taken reduction"),
indistinguishable from MDB here, so each row counts its shots since that date rather than dropping them.

## Excluded shots

Other players' shots (no gear context), shots before any gear packet, shots in flagged captures, and
shots under a Magic Atk. Bonus effect whose size no packet carries: Magic Atk. Boost (190), Wizard's
Roll (313), Vorseal (602), Colure Active (612), ids from the client decode. A constant buff would fold
into the calibration harmlessly, but a roll's value changes per roll, so exclusion is the safe side.

## The job hint

Magic Defense Bonus is a trait of few jobs. Tiers, BG Wiki and FFO's 魔法防御力アップ agreeing: WHM
10/30/50/70/81/91 and RUN 10/30/50/70/76/91/99 give 10/12/14/16/18/20(/22), RDM 25/45/96 gives
10/12/14, BLU from 50 by set spells gives 10 then 12 at 99; PLD and NIN have none (the owner's first
list named PLD; both wikis say otherwise). The sign shows the jobs whose value at the mob's top level
equals the estimate, and shows none when nothing matches (Lady Lilith's 50 is native). It is weak the
way two_hour is: Tenzen carries 20 without being any of them.

## Later

Per-element resist tiers (the 1/2 1/4 1/8 ladder per element is the mob's elemental resistance rank)
read straight off quickdraw_fits by SQL when the owner wants them; nothing re-solves.

The jobs query reads its fights CTE some fifteen times, and a CTE runs again at every reference. Reading
the bestiary view there repeated its one-copy-per-fight join, an aggregation of the whole archive, each
time, which outgrew the reader's memory as the archive did (2 GB, failing from 2026-12-29). The CTE now
reads bestiary_fights itself and finds each fight's owner within the mob's own rows, a primary key scan:
copies of a fight share its zone and mob. Same rows, about half the memory, measured on the production
archive (1.0 to 1.25 GiB across Teodor, Goblin Leecher, and Lady Lilith).
