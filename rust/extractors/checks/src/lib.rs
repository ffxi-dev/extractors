//! battle/checks.py: each /check reply to the character (0x029 170 to 178, 249), with the evasion and
//! defense tiers its message names. Its Python twin keeps the docs.

use xc_core::combat::Resends;
use xc_core::extract::{Extractor, Meta, Out, Table, Ty::*};
use xc_core::{Decoded, Field, Packet, S2C, World, row};

static CASTER: Field = Field::new(S2C, 0x029, "UniqueNoCas");
static TARGET: Field = Field::new(S2C, 0x029, "UniqueNoTar");
static MESSAGE: Field = Field::new(S2C, 0x029, "MessageNum");
static DATA: Field = Field::new(S2C, 0x029, "Data");
static DATA2: Field = Field::new(S2C, 0x029, "Data2");

pub static META: Meta = Meta {
    name: "checks",
    version: 1,
    reads: &[(S2C, 0x029)],
    tables: &[Table {
        name: "checks",
        columns: &[
            ("target_id", I64),
            ("target_name", Str),
            ("message", I32),
            ("level", I32),
            ("word", I32),
            ("evasion", Str),
            ("defense", Str),
            ("zone_id", I32),
        ],
    }],
    sparse: true,
};

/// The message's evasion and defense tiers: 170 to 172 high evasion, 173 to 175 neither, 176 to 178 low;
/// within each three, high defense, neither, low (the client's battle messages). 249, impossible to
/// gauge, names none.
fn tiers(msg: i64) -> (Option<&'static str>, Option<&'static str>) {
    const TIER: [&str; 3] = ["high", "neutral", "low"];
    if !(170..=178).contains(&msg) {
        return (None, None);
    }
    let n = (msg - 170) as usize;
    (Some(TIER[n / 3]), Some(TIER[n % 3]))
}

#[derive(Default)]
pub struct Checks {
    resends: Resends,
}

impl Extractor for Checks {
    fn meta(&self) -> &'static Meta {
        &META
    }

    fn packet(&mut self, p: &Packet, f: &Decoded, world: &World, out: &mut Out) {
        let Some(msg) = MESSAGE.int(f) else { return };
        if !((170..=178).contains(&msg) || msg == 249) || CASTER.int(f) != world.character_id {
            return;
        }
        if self.resends.is_resend(p) {
            return;
        }
        let target = TARGET.int(f);
        // A mob /check cannot gauge answers its level as 0xFFFFFFFF.
        let level = DATA.int(f).filter(|&l| msg != 249 && 0 < l && l < 256);
        let word = if msg == 249 { None } else { DATA2.int(f) };
        let (evasion, defense) = tiers(msg);
        out.emit(
            "checks",
            Some(p),
            row! {
                target_id: target, target_name: world.name(target), message: msg, level: level, word: word,
                evasion: evasion, defense: defense, zone_id: world.zone,
            },
        );
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use xc_core::V;
    use xc_core::testing::{Drive, MEMBER, MOB, MapFields, PLAYER, drive};

    fn reply(cas: i64, msg: i64, level: i64, word: i64) -> (u16, MapFields) {
        let f = MapFields::new().int("UniqueNoCas", cas).int("UniqueNoTar", MOB).int("MessageNum", msg);
        (0x029, f.int("Data", level).int("Data2", word))
    }

    #[test]
    fn each_check_with_its_tiers() {
        let bat = MapFields::new().int("UniqueNo", MOB).int("ActIndex", 0x010).text("Data.name", "Apex Bat");
        let out = drive(
            &mut Checks::default(),
            vec![
                (0x00E, bat),
                reply(PLAYER, 170, 146, 71),  // high evasion and defense
                reply(PLAYER, 175, 80, 68),   // low defense
                reply(PLAYER, 177, 80, 68),   // low evasion
                reply(PLAYER, 249, -1, 0),    // impossible to gauge
                reply(MEMBER, 174, 80, 68),   // someone else's check
                reply(PLAYER, 712, 300, 280), // a /checkparam line
            ],
            Drive::default(),
        );
        let r = out.rows("checks");
        let got: Vec<_> = (0..r.len())
            .map(|i| ["message", "level", "word", "evasion", "defense", "target_name"].map(|c| r.get(i, c)))
            .collect();
        let s = |x: &str| V::Str(x.into());
        assert_eq!(
            got,
            [
                [V::Int(170), V::Int(146), V::Int(71), s("high"), s("high"), s("Apex Bat")],
                [V::Int(175), V::Int(80), V::Int(68), s("neutral"), s("low"), s("Apex Bat")],
                [V::Int(177), V::Int(80), V::Int(68), s("low"), s("neutral"), s("Apex Bat")],
                [V::Int(249), V::Null, V::Null, V::Null, V::Null, s("Apex Bat")],
            ]
        );
    }
}
