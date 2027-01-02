"""checks: each /check reply to the character, with the evasion and defense tiers its message names."""

from conftest import MEMBER, MOB, PLAYER, drive

from ffxi_extractors.extractors.battle.checks import Checks

BAT = (0x00E, {"UniqueNo": MOB, "ActIndex": 0x010, "Data.name": "Apex Bat"})


def reply(cas, msg, level, word):
    return (0x029, {"UniqueNoCas": cas, "UniqueNoTar": MOB, "MessageNum": msg, "Data": level, "Data2": word})


def test_each_check_with_its_tiers():
    steps = (
        BAT,
        reply(PLAYER, 170, 146, 71),  # high evasion and defense
        reply(PLAYER, 175, 80, 68),  # low defense
        reply(PLAYER, 177, 80, 68),  # low evasion
        reply(PLAYER, 249, -1, 0),  # impossible to gauge
        reply(MEMBER, 174, 80, 68),  # a party member's check
        reply(PLAYER, 712, 300, 280),  # a /checkparam line
    )
    got = [
        (r["message"], r["level"], r["word"], r["evasion"], r["defense"], r["target_name"])
        for r in drive(Checks, *steps)["checks"]
    ]
    assert got == [
        (170, 146, 71, "high", "high", "Apex Bat"),
        (175, 80, 68, "neutral", "low", "Apex Bat"),
        (177, 80, 68, "low", "neutral", "Apex Bat"),
        (249, None, None, None, None, "Apex Bat"),
    ]
