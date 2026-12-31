# Spec Delta

## ADDED Requirements

### Requirement: Each Quick Draw shot is recorded with the recorder's context
The quickdraw_shots fact SHALL record each Quick Draw result (category 6, action_id 125 to 132, resend
copies skipped), by anyone in view: the element, the damage or the status slept (141) or dispelled (322),
and, for the recorder's own shots, the gun, ammo, main and sub worn then, a hash of the whole outfit, the
zone's weather, the Vana'diel day from the packet's time, and the recorder's active effects among the
Magic Atk. Bonus ones of unknown size (190, 313, 602, 612).

#### Scenario: A resend
- **WHEN** a Fire Shot's action packet comes again marked resend
- **THEN** only the first makes a row

#### Scenario: Another player's shot
- **WHEN** a character other than the recorder shoots
- **THEN** the row's gear and buff columns are empty, and recorder is false

### Requirement: Mob MDB is estimated from anchored shots
quickdraw.fill SHALL group the recorder's clean damage shots by shooter and outfit, anchor each group on
the damage that is the maximum against at least 3 distinct mobs taken as MDB 0, keep every (S, MAB)
explaining the anchor mobs exactly, and write each mob's integer MDB with the range its shots span, exact
and unexplained counts, capture count, shots since 2025-08-12 (Quick Draw obeys damage taken reduction
since), and an ambiguity flag, into quickdraw_mdb, whole. Each solved shot SHALL go to quickdraw_fits
with its element and resist fraction, so per-element resist tiers can be added later. Shots under a
watched buff, by other players, or in flagged captures SHALL stay out.

#### Scenario: Lady Lilith
- **WHEN** a calibrated group's shots on one mob are repeatedly the same value fitting MDB 50 unresisted
  and -25 at half
- **THEN** the mob's estimate is 50, unambiguous

#### Scenario: One resisted shot
- **WHEN** a mob's only shot fits MDB 0 at half resist and MDB 100 full
- **THEN** the row is ambiguous, and a full hit beside it resolves to 0

#### Scenario: Calibration slack
- **WHEN** no day or weather variant pins the calibration and every surviving calibration that explains
  a mob's repeated shot reads it as MDB 10
- **THEN** the estimate is 10, unambiguous, the drift of a point or two folded into lo and hi

#### Scenario: MDB that moves mid-fight
- **WHEN** a mob's shots fit 14 and then 20
- **THEN** the estimate is the better-fitting value and lo to hi is 14 to 20

### Requirement: A mob page reads its Quick Draw evidence
The bestiary_quickdraw page query SHALL answer, for one zone and mob name, flagged captures left out: the
mdb row from quickdraw_mdb, Light Shot's sleeps and no-effects, and Dark Shot's dispels by status and its
no-effects, each with counts and up to 3 packets in Lens. The bestiary_jobs query SHALL add the mdb sign,
only when unambiguous with 2 exact shots or more: the estimate, with the jobs whose Magic Defense Bonus
trait at the mob's top level gives it (WHM 10, RDM 25, RUN 10, BLU 50 by set spells; PLD and NIN lack
it), and no jobs when no trait value matches. The sign is weak: it never proves a job.

#### Scenario: Level 75, MDB 16
- **WHEN** a level 75 mob's estimate is 16
- **THEN** the sign names RUN and WHM, whose trait reads 16 at 70

#### Scenario: A native value
- **WHEN** the estimate is 50, which no trait gives
- **THEN** the sign shows 50 with no jobs
