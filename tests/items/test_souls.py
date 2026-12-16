"""Soul plates and reflectors: each one's exdata decoded from 0x020, a zone-in's list of the same giving no
row, and a plate tied to the mob a trapper was just used on. The exdata layout is the client's own: The
Colosseum's events 111 and 112 unpack the same bits to read a reflector back to its owner."""

from conftest import MOB, PLAYER, P, drive

from ffxi_extractors.extractors.items.souls import Souls

# A Soul Plate of a level 1 Tiny Mandragora, pool 193, Beast Killer (455) at 8 FP, quality 7:
# IZzHvzFfIlo7 packet 1042, taken at packet 1034.
PLATE = [169, 167, 119, 153, 184, 119, 100, 229, 135, 62, 254, 88, 64, 0,
         0, 0, 0, 0, 193, 0, 129, 227, 64, 28]  # fmt: skip
# Its reflector once Defense Bonus (221) at level 1 was added: IZzHvzFfIlo7 packet 14618.
REFLECTOR = [0, 16, 12, 0, 0, 224, 26, 232, 134, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]


def item(bag, slot, item_id, attr):
    f = {"Category": bag, "ItemIndex": slot, "ItemNo": item_id}
    return 0x020, {**f, **{f"Attr[{i}]": b for i, b in enumerate(attr)}}


def named(uid, name):
    return 0x00E, {"UniqueNo": uid, "ActIndex": uid & 0xFFF, "Data.name": name}


def shot(target, message, value, trapper=18721):
    return 0x028, {
        P + "actor_id": PLAYER, P + "cmd_no": 5, P + "cmd_arg": trapper, P + "target_count": 1,
        P + "targets[0].target_id": target, P + "targets[0].result_count": 1,
        P + "targets[0][0].message": message, P + "targets[0][0].value": value,
    }  # fmt: skip


def test_a_plate_decodes_and_ties_to_the_trappers_target_once():
    got = drive(
        Souls,
        named(MOB, "Tiny Mandragora"),
        shot(MOB, 515, 2477),
        item(0, 53, 2477, PLATE),
        item(0, 53, 2477, PLATE),  # a zone-in lists it again: no row
    )["soul_plates"]
    assert len(got) == 1
    r = got[0]
    assert (r["name"], r["pool_id"], r["level"], r["skill_id"], r["fp"], r["quality"]) == (
        "TinyMandragora", 193, 1, 455, 8, 7)  # fmt: skip
    assert (r["trap_idx"], r["mob_id"], r["mob_name"]) == (1, MOB, "Tiny Mandragora")


def test_a_plate_of_another_name_or_long_after_is_not_the_shots():
    steps = [named(MOB, "Wild Rabbit"), shot(MOB, 515, 2477), item(0, 53, 2477, PLATE)]
    assert drive(Souls, *steps)["soul_plates"][0]["trap_idx"] is None, "the shot named another mob"
    steps = [named(MOB, "Tiny Mandragora"), shot(MOB, 515, 2477), item(0, 53, 2477, PLATE)]
    got = drive(Souls, *steps, times=[0, 0, 60_000])["soul_plates"]
    assert got[0]["trap_idx"] is None, "a minute later: carried in, not this shot's"
    steps = [named(MOB, "Tiny Mandragora"), shot(MOB, 516, 0), item(0, 53, 2477, PLATE)]
    assert drive(Souls, *steps)["soul_plates"][0]["trap_idx"] is None, "the shot missed"


def test_a_reflector_decodes_name_pool_temper_and_its_skills():
    got = drive(Souls, item(0, 76, 2478, REFLECTOR))["soul_reflectors"]
    r = got[0]
    assert (r["pool_id"], r["exp"], r["discipline"], r["temperament"], r["aggressiveness"], r["level"]) == (
        193, 0, 0, 14, 10, 1)  # fmt: skip
    assert (r["skill_ids"], r["skill_levels"]) == ([221], [1])
