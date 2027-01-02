# extractors Specification

## Purpose
How extractors read packets: through packets' layouts, by client version, with a field a packet lacks giving an unknown value, never a failed capture.

## Requirements

### Requirement: A short 0x00B gives no zone server
The zones extractor SHALL read 0x00B through ffxi_packets, and SHALL record no server when the packet ends before the address and port.

#### Scenario: A 0x00B with only its header
- **WHEN** a capture's 0x00B is four bytes and a zone-in follows
- **THEN** the zone-in is recorded with no server, and the capture does not fail

#### Scenario: A whole 0x00B
- **WHEN** a 0x00B with logout state 2 carries 10.20.30.40 and port 54230
- **THEN** the next zone-in's server is 10.20.30.40:54230

### Requirement: A capture's packets decode in its client version's layouts
The decoder SHALL pick each packet's layout as packets picks it, by the client version in the capture's header. A capture whose header names no client version (a PacketViewer import, a captain log's build) SHALL pick by the version live when its first packet was recorded.

#### Scenario: A party member before Master Levels
- **WHEN** YwMILwxCkmfL, recorded 2020-02-03 with no client version in its header, lists Yoran-Oran in a 0x0DD
- **THEN** the party row names Yoran-Oran, not ran-Oran: before 30211103_1 the name starts at 0x26

#### Scenario: A capture with a client version
- **WHEN** a capture's header names 30261102_1
- **THEN** its 0x0DD and 0x0E2 decode in today's layout, the name at 0x28

### Requirement: A TP move under Mighty Strikes says nothing of its crits
The bestiary SHALL give a TP move no hit and no crit when the same mob used Mighty Strikes (mob skill 688, 1008, 2242, or 2939) in the 50 s before it, since Mighty Strikes makes every hit crit for 45 s. A move's crit rate counts only the other uses.

#### Scenario: A crit 7 s after Mighty Strikes
- **WHEN** a mob's Slam Dunk crits 7 s after its Mighty Strikes (XKi5H7zHD9aJ, packets 56846 and 57050)
- **THEN** that use counts as neither a hit nor a crit of Slam Dunk

#### Scenario: A crit 60 s after
- **WHEN** a mob's move crits 60 s after its Mighty Strikes
- **THEN** it counts as a hit and a crit

### Requirement: A mob page reads its job signs
The bestiary_jobs page query SHALL give, per card (model), each sign a mob's kept fights show of a job: Double Attack (3 or more of 30 or more rounds whose first swing hit swung twice), Triple Attack (2 or more of 30 rounds swung 3 or more times), Zanshin (the mob card's Possible Zanshin rule), fists or two weapons (an off-hand swing in half of 20 rounds), Kick Attacks (3 or more kicks, 3% of 30 rounds), Guard and Counter (3 or more, 1% of 200 swings at it), ranged attacks (3 or more: RNG, COR, NIN, THF), a pet (the entity after it, named as a mob's wyvern, avatar or elemental, or automaton: DRG, SMN, PUP; none for a mob named as a pet), a "Resist!" to a status, each spell it cast, the fast_cast view's mob, the elemental_celerity view's mob (BLM from 50, GEO from 55, its packets its elemental casts), and each job's two-hour or ability it used. A double or triple in over 60% of rounds is the mob's kind's attack and gives no sign. Each sign SHALL name the jobs that give it at the mob's top level (BG Wiki's job traits, blue magic left out; a spell's jobs from retail-resources' spells, as spell_jobs), its count and its chances, and up to 3 of its packets as Lens links. A resist trait no job holds names none.

#### Scenario: Ark Angel MR
- **WHEN** a mob swings 3 times in 95 of 2,114 rounds, meets Gravity and Slow with "Resist!", and uses Perfect Dodge and Charm
- **THEN** its signs are Triple Attack (THF), Resist Gravity (THF), Resist Slow (BST, PUP, SMN, DNC), Perfect Dodge (THF), and Charm (BST), each with its packets

#### Scenario: A party member's copy
- **WHEN** two recorders upload one fight
- **THEN** its rounds count once, from the kept copy

#### Scenario: Dual Wield's level
- **WHEN** a level 20 mob swings an off hand every round
- **THEN** the sign names DNC, MNK, NIN, and PUP, not THF, whose Dual Wield comes at 83

#### Scenario: A Dragoon's wyvern
- **WHEN** the entity after Mamool Ja Spearman is Mamool Ja's Wyvern
- **THEN** its signs hold a pet, wyvern, naming DRG, its packet the wyvern's first update

### Requirement: A mob page reads Elemental Celerity
The elemental_celerity table, which store.fill_whole writes whole beside fast_cast, SHALL list each mob of top level 50 or more (or unknown) whose elemental magic (retail-resources' skill ElementalMagic) finishes faster than its other spells, each cast against its spell's reference: the median of each mob's median cast time among 3 or more mobs under level 50, 1 s or longer; for a spell no 3 mobs under 50 cast, the median of each caster's cast over its elemental speed on referenced spells, 3 or more casters; else the lowest ten-level band 3 mobs cast it in, which counts only for a mob with no elemental spell referenced otherwise and names that band. A cast under 30% of its spell's median or reference is left out. A mob passes when the median of its elemental casts over the median of its other casts is 0.92 or less, and its elemental casts at or under 0.92 of its other median clearly outnumber its other casts there (95% Wilson intervals apart). The mob page SHALL give the view's row.

#### Scenario: A Black Mage kind
- **WHEN** a level 75 mob casts Fire and Choke at 0.8 of three level 40 mobs' casts, Sleep at theirs, and Fire III, which no mob under 50 casts, at 4,800 ms beside two other casters at 0.8 on Fire
- **THEN** it has Elemental Celerity at 0.8 over 3 spells, Fire III's reference 6,000 ms

#### Scenario: Fast Cast
- **WHEN** a mob casts Fire and Sleep both at 0.8
- **THEN** it has no Elemental Celerity

#### Scenario: Under 50
- **WHEN** a level 40 mob casts Fire at 0.8 and Sleep at 1.0
- **THEN** it has no Elemental Celerity: no job holds the trait under 50

### Requirement: A mob page reads fast TP and moves that cost no TP
The bestiary SHALL keep, per fight, each TP move after the fight's first (tp_gain): its mob skill, the time from the previous move to this one's start (its readies, else the move), the mob's rounds at the recorder, its own hits (a Ranged Attack's counted after it), the hits it took (melee, ranged, a counter, and one per weapon skill, damaging ability, or trust's or pet's move), and the damaging spells it took, resends left out. A stretch's explained TP is its own hits at the mob's TP a hit (mob_tp, by the card's median delay), 170 a hit taken, and 100 a damaging spell; a stretch scores when the mob swung at the recorder through half of it or more, 2 rounds or more. A move that costs no TP (Ranged Attack, a job's two-hour or ability: tp_free) leaves the mob's TP as it was, so the stretches join across it (tp_stretches).

The bestiary_jobs page query SHALL give, on a card with 20 auto-attack intervals, Meikyo Shisui's fights and a mob named as a pet left out, naming no job:
- tp_free, per move whose scored uses come short (under 1,000) clearly more often than the mob's other moves' (tp_free_shown: 5 uses or more over 2 captures, the others 10 or more, Wilson's 95% lower bound at 0.5 and over the others' upper bound), id the move, n its short uses, of its scored ones;
- fast_tp, with those moves joined across too, at 10 scored stretches or more in 3 fights and 2 captures, Wilson's 95% lower bound of the short share at 0.5 or more, and most stretches short in 2 captures or more (tp_fast): Regain or Store TP; its id the median explained TP, n the short stretches, of the scored ones.
Each with 3 short ones' packets.

#### Scenario: Hydra
- **WHEN** a mob misses the recorder nearly every round, no one hits it, and it uses a move every 30 s, in most stretches of 18 captures
- **THEN** its signs hold fast_tp, its median explained TP about 200

#### Scenario: Shield Strike
- **WHEN** Ark Angel EV's Shield Strike comes with no TP behind it in 262 of 274 uses and its other moves with enough
- **THEN** its signs hold tp_free for Shield Strike, and its other moves' stretches run across it

#### Scenario: One capture
- **WHEN** every short stretch comes from one capture
- **THEN** there is no fast_tp sign

### Requirement: A mob page reads its Steal, Mug, and Despoil
The bestiary_steals page query SHALL give, per ability, success, item, and Petra (message 133, which takes neither an item nor gil), over the mob's steals rows, no Flagged capture, a party's copies of one use (the same user, mob, result, and item or gil within a minute) once: the uses (n), the gil they took in all, the uses that took gil (gil_n), their least, most, and median (quantileExact), and the newest use's packet as a Lens link.

#### Scenario: Mug's gil
- **WHEN** three Mugs of a mob take 30, 80, and 50 gil, and a party member's capture holds the first again
- **THEN** its Mug row gives 3 uses, 3 with gil, 30 to 80, median 50, and the third's packet

#### Scenario: A Petra
- **WHEN** a Mug takes a Petra
- **THEN** it is a row of its own, with no gil

### Requirement: A mob page reads its Soul Plates
The souls unit SHALL decode each Soul, Gauger, or Fiend Plate and each Soul Reflector a bag slot of the character's takes or changes to (0x020), a zone-in's list of the same giving no row, by the layout The Colosseum's events 111 and 112 read the same words with: a plate's packed monster name, pool id, level, feral skill, FP, and quality; a reflector's name words, pool id, exp, discipline, temperament, aggressiveness, level, and feral skills. A plate landing within 30 s of a Soultrapper's or Fiendtrapper's hit (0x028, category 5, message 515, its value the plate) on a mob whose name packs to the plate's SHALL carry the hit's packet, mob, name, and zone; a hit on a mob named otherwise, or a plate later than that, carries none. The soul_readings fact SHALL decode what the Colosseum counters read back (zone 71: event 111 a traded plate's appraisal, tied to the trade's plate by its slot; event 112 a reflector's confirmation, whose parameters hold its exdata words, the monster's main and support job, its born-with skills, its family, and its FP). Feral skill ids SHALL name the client's Pankration string table (pankration_names), families family_names.

The bestiary_souls page query SHALL give, over no Flagged capture: the mob's plates, one row per distinct content, tied by a trapper's hit in the page's zone (trapped = 1) or by packed name alone (trapped = 0, which says nothing of the zone); the reflectors whose pool its plates name, one row per pool and name words at its newest state; the counters' readouts for those pools or that packed name; and a name row for every Pankration and family id the parts use, in the newest release involved. No plate, no rows.

#### Scenario: A plate trapped on camera
- **WHEN** a Soultrapper hits Tiny Mandragora (message 515) and a Soul Plate packing TinyMandragora lands in the bag 8 packets later
- **THEN** the mob's page gives the plate with its level, skill, FP, and quality, trapped, its Lens link the hit

#### Scenario: A zone-in lists the plate again
- **WHEN** the next zone-in lists the same plate in the same slot
- **THEN** no new row

#### Scenario: A reflector read back
- **WHEN** the owner trades the reflector to a Colosseum counter and asks for its data
- **THEN** the readout gives the monster's main and support job, family, FP, and skills, tied by its pool

### Requirement: Names give each spell's jobs
The names load SHALL keep, for each release, each spell's jobs and the level each learns it at (spells' level_required, MON left out), as names of kind spell_job, which the spell_jobs view reads: release, id, job, level.

#### Scenario: Protect
- **WHEN** a release lists Protect at WHM 7, RDM 7, and PLD 10
- **THEN** spell_jobs has those three rows for it

### Requirement: A second character's session starts its units over
A capture can hold two characters' sessions back to back: a PacketViewer import concatenates logs. When the packets name a different character (0x00A's or 0x037's UniqueNo), the obtained, keyitems, and events units SHALL drop the state they kept of the first: the second's containers, key item tables, and quest logs are its starting state, not gains, losses, or changes.

#### Scenario: oTiDLnLvgCnO's seam
- **WHEN** Damisha's session follows Mystore's and her inventory, key item tables, and quest logs arrive
- **THEN** no obtained, keyitems, or log_changes rows come from the difference against Mystore's state

### Requirement: Only an NPC's message marks a first-list key item gained
A key item in the first 0x055 list of its table SHALL count as gained only when the event under way has a 0x02A message from an NPC (UniqueNo 0x1000000 or higher) naming it. A message the character speaks only names a key item it already holds.

#### Scenario: The GPS crystal's stars
- **WHEN** the character's own message "1 star on your GPS crystal has come aglow" (oTiDLnLvgCnO packet 198) names key item 2398 during the Mog Garden zone-in event, and the first table 4 list holds it
- **THEN** no gained row comes from it

### Requirement: A capture's finds count only what it fought, checked, or scanned
capture_finds SHALL hold one row per capture and thing it showed, for vault's capture points (`add-capture-points`): a mob only when the capture fought it, checked it, or widescanned it; and one row per fight for each claimed kill, its auto-attack rounds, and each TP move with a ready time on a capture with millisecond times.

#### Scenario: A mob walked past
- **WHEN** a capture only saw a Crab come into view
- **THEN** it has no mob row for the Crab, and has one for a Bat it checked

#### Scenario: A party's copies
- **WHEN** two captures hold the same fight
- **THEN** their kill rows share its fight_key

### Requirement: An action counts under the model in force at its packet
The `model_actions` fact SHALL group a capture's actions, resends left out, by zone, the actor's `model_id` and `sub_kind` from its last `entity_looks` state at or before the action's packet, `actor_is_mob`, category, and animation, counting them, with the first such action's packet as the row's `idx`. An actor no update described, or one wearing a humanoid look, SHALL count with no model.

#### Scenario: A mob changes model mid-capture
- **WHEN** a mob is model 1796 from packet 1 and 1797 from packet 50, and uses animation 648 at packets 10, 20, and 60, with a resend of the packet-20 use at 21
- **THEN** model 1796 counts 2 uses with idx 10, model 1797 counts 1, and the resend counts nowhere

#### Scenario: An action before any look
- **WHEN** an entity acts before any update (0x00E) described it
- **THEN** its action counts with no model and no sub_kind

### Requirement: The archive answers which models play an animation
The `model_animations` view SHALL sum `model_actions` across every capture but the Flagged: for each model (-1 when none), sub_kind, `actor_is_mob`, category, and animation, the total count, how many captures hold it, the zones it was seen in, and a sample packet's `lens_url` and `replay_url`.

#### Scenario: Three captures, one Flagged
- **WHEN** the same model's animation is counted twice in each of three captures and one capture is Flagged
- **THEN** the view answers one row with n 4, captures 2, and a lens_url naming the first kept capture's first such packet
