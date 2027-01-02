# Tasks

- [x] 1.1 `checks` records each /check reply to the character with level, word, and tiers. Verify `tests/battle/test_checks.py`, `cargo test -p xc-checks`
- [x] 1.2 `check_results` carries accuracy and attack with age and freshness, and the bounds from fresh readings only. Verify `tests/facts/test_check_results.py`
- [x] 2.1 `melee` v2 carries the recorder's hand accuracy, DEX, checked defense, target name and level, freshness, and whether a damage cut or crit effect was on. Verify `tests/facts/test_melee.py`
- [x] 2.2 `mobstats.fill` writes `mob_stats` from checks (exact evasion, defense bounds), hit rate, crit rate, hits taken, and Quick Draw, and `mob_stats_wanted`, whole. Verify `tests/test_mobstats_fill.py`
- [x] 2.3 `bestiary_stats` answers a mob's rows and wants. Verify `tests/pages/test_page_stats.py`
- [x] 3.1 `magic_casts` records each Blue Magic and elemental damage spell on a mob with the recorder's INT, MND, CHR, freshness, outfit, day, weather, and watched Magic Atk. Bonus effects. Verify `tests/facts/test_magic.py`
- [x] 3.2 `mobstats` fits INT, MND, and CHR from Eyes On Me, Mind Blast, and Cursed Sphere with K unknown per caster, spell, mob, and outfit; the guide's Alexander series lands inside each range. Verify `tests/test_mobstats_fill.py`
- [x] 3.3 `stats_wanted` answers the Wanted page's list, the research's first. Verify `tests/pages/test_page_stats.py`
- [x] 3.4 A row past its bar with a limit on one side stands, and the wanted list asks to close it. Verify `tests/test_mobstats_fill.py::test_hit_rate_at_the_cap_is_a_bound`
- [x] 3.5 Under level 99 the Blue Magic fit tries the level constant from 0.5 to 1. Verify `tests/test_mobstats_fill.py::test_blue_magic_under_99_tries_the_level_constant`
- [x] 3.6 A row past its bar that fits no value is no near-bar want. Verify `tests/test_mobstats_fill.py::test_a_hit_no_attack_allows_says_so`
- [x] 3.7 A defense row's wanted capture names attack, not accuracy. Verify `tests/test_mobstats_fill.py::test_check_bounds_meet_in_an_exact_evasion`
- [ ] 4.1 On prod after the Scholar install: a mob with exact evasion from /check, an INT/MND/CHR fit, an AGI range, Raubahn from the March 2026 captures, and Lady Lilith's MDB
