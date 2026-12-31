# Spec Delta

## ADDED Requirements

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
