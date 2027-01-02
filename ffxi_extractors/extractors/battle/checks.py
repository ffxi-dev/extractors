import pyarrow as pa

from ffxi_extractors.extract import Column, Extractor, Table


class Checks(Extractor):
    name = "checks"
    version = 1
    doc = "Each /check reply to the character, with the evasion and defense tiers its message names."
    reads = frozenset({(0, 0x029)})
    tables = (
        Table(
            "checks",
            "One row per /check reply to the character (0x029 170 to 178, 249), resends skipped. The message"
            " names the mob's evasion against the character's accuracy and its defense against the"
            " character's attack: 170 to 172 high evasion, 173 to 175 neither, 176 to 178 low, and within"
            " each three high defense, neither, low. 249 is impossible to gauge.",
            (
                Column("target_id", pa.int64(), "The mob checked."),
                Column(
                    "target_name",
                    pa.string(),
                    "Its name as the client spells it (0x00E), as the bestiary names mobs.",
                ),
                Column("message", pa.int32(), "The reply's message, 170 to 178 or 249."),
                Column("level", pa.int32(), "The mob's level (Data); none for 249."),
                Column(
                    "word",
                    pa.int32(),
                    "Data2: the message naming how tough it seems against the character's level.",
                ),
                Column("evasion", pa.string(), "high, neutral, or low; none for 249."),
                Column("defense", pa.string(), "high, neutral, or low; none for 249."),
                Column("zone_id", pa.int32(), "The zone."),
            ),
        ),
    )
