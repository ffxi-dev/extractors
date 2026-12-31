# Tasks

- [x] 1.1 `model_actions` groups a capture's actions by the actor's model and the action's shape, resends left out. Verify `tests/facts/test_model_actions.py`, `tests/test_expected.py`
- [x] 1.2 `model_animations` sums them across captures, Flagged left out, with a sample packet proving each row. Verify `tests/facts/test_model_actions.py`
- [x] 1.3 `actions.resend`'s note says to filter before counting
- [x] 2.1 On prod (2026-12-31, Scholar at v2.25.0, scholar#442): model_actions done on all 10,508 captures, 1,360,807 rows, and model_animations answered model 1796's animations in 11 ms over 13.97 MiB
