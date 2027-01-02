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
