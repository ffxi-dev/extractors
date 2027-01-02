# Tasks

- [x] 1.1 `checks` records each /check reply to the character with level, word, and tiers. Verify `tests/battle/test_checks.py`, `cargo test -p xc-checks`
- [x] 1.2 `check_results` carries accuracy and attack with age and freshness, and the bounds from fresh readings only. Verify `tests/facts/test_check_results.py`
- [x] 2.1 `melee` v2 carries the recorder's hand accuracy, DEX, checked defense, target name and level, freshness, and whether a damage cut or crit effect was on. Verify `tests/facts/test_melee.py`
- [x] 2.2 `mobstats.fill` writes `mob_stats` from checks (exact evasion, defense bounds), hit rate, crit rate, hits taken, and Quick Draw, and `mob_stats_wanted`, whole. Verify `tests/test_mobstats_fill.py`
- [x] 2.3 `bestiary_stats` answers a mob's rows and wants. Verify `tests/pages/test_page_stats.py`
