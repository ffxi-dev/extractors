import pyarrow as pa

from ffxi_extractors.extract import Column, Extractor, Table


class Souls(Extractor):
    """Each Soul Plate and Soul Reflector the character held, its exdata (0x020 Attr) decoded, and the plate
    tied to the mob a Soultrapper or Fiendtrapper was just used on (0x028, category 5, message 515).

    The exdata layout is the client's own: The Colosseum's events 111 and 112 (zone 71, decompiled from the
    event DAT) unpack the same words bit for bit to read a reflector back to its owner. Feral skill ids name
    the client's Pankration string table (pankration_names), not mob skills."""

    name = "souls"
    version = 1
    doc = "Each Soul Plate and Soul Reflector the character held, decoded, the plate tied to its mob."
    reads = frozenset({(0, 0x020), (0, 0x028)})
    sparse = False  # 0x020 is one of the world's packets
    tables = (
        Table(
            "soul_plates",
            "One row per Soul, Gauger, or Fiend Plate a bag slot of the character's took or changed to"
            " (0x020), its exdata decoded; a zone-in's list of the same plate gives no row. A plate names its"
            " monster itself: 16 characters packed 7 bits each, spaces and punctuation left out"
            " (TinyMandragora). When the plate lands within 30 s of a trapper's hit (0x028, message 515) on a"
            " mob of that name, the hit's mob and zone tie it to the capture's own evidence.",
            (
                Column("container", pa.int32(), "The bag: 0 inventory, as holdings."),
                Column("item_index", pa.int32(), "The slot in it."),
                Column("item_id", pa.int32(), "2477 Soul Plate, 2480 Gauger Plate, or 2560 Fiend Plate."),
                Column("name", pa.string(), "The monster's name as the plate packs it."),
                Column("pool_id", pa.int32(), "The monster kind's id, as the reflector keeps it."),
                Column("level", pa.int32(), "The monster's level when trapped."),
                Column("skill_id", pa.int32(), "The plate's feral skill: pankration_names names it."),
                Column("fp", pa.int32(), "The skill's FP cost as the plate carries it."),
                Column("quality", pa.int32(), "The shot's quality, 0 to 63."),
                Column("trap_idx", pa.int64(), "The trapper hit's packet, when one ties the plate."),
                Column("mob_id", pa.int64(), "That hit's mob."),
                Column("mob_name", pa.string(), "Its name as the client spells it, as the bestiary's."),
                Column("zone_id", pa.int32(), "The zone it was trapped in."),
            ),
        ),
        Table(
            "soul_reflectors",
            "One row per Soul Reflector or Official Soul Reflector state a bag slot of the character's took"
            " or changed to (0x020), its exdata decoded; a zone-in's list of the same gives no row. A"
            " reflector carries no monster name: pool_id ties it to the plates it was forged from. The"
            " discipline, temperament, and aggressiveness words are the accumulated values The Colosseum's"
            " event 112 reads out, shown in eighths: discipline over 16, the other two over 2.",
            (
                Column("container", pa.int32(), "The bag: 0 inventory, as holdings."),
                Column("item_index", pa.int32(), "The slot in it."),
                Column("item_id", pa.int32(), "2478 Soul Reflector or 2500 Official Soul Reflector."),
                Column("name_first", pa.int32(), "The pet name's first word, 0 to 63, picked at screening."),
                Column("name_second", pa.int32(), "Its second word, 0 to 63."),
                Column("pool_id", pa.int32(), "The monster kind's id, as its plates carry."),
                Column("exp", pa.int32(), "Experience into the level, of the 200 a level takes."),
                Column("discipline", pa.int32(), "Accumulated discipline, 0 to 127."),
                Column("temperament", pa.int32(), "Accumulated temperament, 0 to 15: tame to wild."),
                Column("aggressiveness", pa.int32(), "Accumulated aggressiveness, 0 to 15: defensive on."),
                Column("level", pa.int32(), "The monster's Pankration level."),
                Column("skill_ids", pa.list_(pa.int64()), "Its feral skills: pankration_names names them."),
                Column("skill_levels", pa.list_(pa.int64()), "Each skill's level, in skill_ids' order."),
            ),
        ),
    )
