//! items/souls.py, line for line: each Soul Plate and Soul Reflector the character held, its exdata (0x020
//! Attr) decoded, and the plate tied to the mob a trapper was just used on. Its Python twin keeps the docs.
//!
//! The exdata layout is the client's own: The Colosseum's events 111 and 112 (zone 71, decompiled from the
//! event DAT) unpack the same words bit for bit to read a reflector back to its owner, and the plate half
//! matches what a plate shows in game. Feral skill ids name the client's Pankration string table
//! (retail-resources' pankration), not mob skills.

use std::collections::HashMap;
use std::sync::LazyLock;

use xc_core::extract::{Extractor, Meta, Out, Table, Ty::*};
use xc_core::{Decoded, Field, Packet, S2C, World, row};

/// Soul Plate, Gauger Plate, Fiend Plate.
const PLATES: [i64; 3] = [2477, 2480, 2560];
/// Soul Reflector, Official Soul Reflector.
const REFLECTORS: [i64; 2] = [2478, 2500];
/// Soultrapper, Soultrapper 2000, Fiendtrapper: the items that take a plate.
const TRAPPERS: [i64; 3] = [18721, 18724, 19204];
/// The action message when a trapper takes a plate; its value is the plate item.
const TOOK: i64 = 515;
/// How long after a trapper's shot its plate may land in the bag.
const TRAP_MS: i64 = 30_000;

pub static META: Meta = Meta {
    name: "souls",
    version: 1,
    reads: &[(S2C, 0x020), (S2C, 0x028)],
    // 0x020 is one of the world's packets.
    sparse: false,
    tables: &[
        Table {
            name: "soul_plates",
            columns: &[
                ("container", I32),
                ("item_index", I32),
                ("item_id", I32),
                ("name", Str),
                ("pool_id", I32),
                ("level", I32),
                ("skill_id", I32),
                ("fp", I32),
                ("quality", I32),
                ("trap_idx", I64),
                ("mob_id", I64),
                ("mob_name", Str),
                ("zone_id", I32),
            ],
        },
        Table {
            name: "soul_reflectors",
            columns: &[
                ("container", I32),
                ("item_index", I32),
                ("item_id", I32),
                ("name_first", I32),
                ("name_second", I32),
                ("pool_id", I32),
                ("exp", I32),
                ("discipline", I32),
                ("temperament", I32),
                ("aggressiveness", I32),
                ("level", I32),
                ("skill_ids", ListI64),
                ("skill_levels", ListI64),
            ],
        },
    ],
};

static BAG: Field = Field::new(S2C, 0x020, "Category");
static SLOT: Field = Field::new(S2C, 0x020, "ItemIndex");
static ITEM: Field = Field::new(S2C, 0x020, "ItemNo");
static ATTR: LazyLock<[Field; 24]> =
    LazyLock::new(|| std::array::from_fn(|i| Field::new(S2C, 0x020, format!("Attr[{i}]").leak())));

/// The monster's name as a plate packs it: 16 characters of 7 bits each over bytes 0 to 13, highest bits
/// first, one below '0' or above 'z' (a space, an apostrophe, a hyphen) left out.
fn unpack_name(a: &[u8; 24]) -> String {
    let mut out = String::new();
    let (mut rem, mut shift) = (0u8, 1u32);
    for &cur in &a[..14] {
        let ch = (cur >> shift) | rem;
        if (48..=122).contains(&ch) {
            out.push(ch as char);
        }
        rem = (cur << (7 - shift)) & 0x7F;
        if shift == 7 {
            if (48..=122).contains(&rem) {
                out.push(rem as char);
            }
            (rem, shift) = (0, 1);
        } else {
            shift += 1;
        }
    }
    out
}

/// A mob's name as a plate would pack it, for the match against a trapper's target.
fn packed(name: &str) -> String {
    name.chars().filter(char::is_ascii_alphanumeric).take(16).collect()
}

fn word(a: &[u8; 24], at: usize) -> i64 {
    u32::from_le_bytes(a[at..at + 4].try_into().unwrap()) as i64
}

/// A reflector's feral skills: 7 entries of 19 bits (a 12-bit skill id, then its level), the stream's first
/// 5 bits the top of word 1, the rest bytes 8 to 23.
fn skills(a: &[u8; 24]) -> (Vec<Option<i64>>, Vec<Option<i64>>) {
    let rest = u128::from_le_bytes(a[8..24].try_into().unwrap());
    let (mut ids, mut levels) = (Vec::new(), Vec::new());
    for k in 0..7usize {
        let v = match k {
            0 => (word(a, 4) >> 27) as u128 | (rest & 0x3FFF) << 5,
            _ => (rest >> (19 * k - 5)) & 0x7FFFF,
        } as i64;
        if v & 0xFFF != 0 {
            ids.push(Some(v & 0xFFF));
            levels.push(Some((v >> 12) & 0x7F));
        }
    }
    (ids, levels)
}

/// A trapper's hit, until its plate lands in the bag.
struct Trap {
    idx: i64,
    ts_ms: i64,
    mob_id: Option<i64>,
    mob_name: Option<String>,
    zone_id: Option<i64>,
    item: i64,
}

#[derive(Default)]
pub struct Souls {
    /// (bag, slot) -> the item and exdata last emitted, so a zone-in's list of the same gives no row.
    slots: HashMap<(i64, i64), (i64, [u8; 24])>,
    trap: Option<Trap>,
}

impl Extractor for Souls {
    fn meta(&self) -> &'static Meta {
        &META
    }

    fn packet(&mut self, p: &Packet, f: &Decoded, world: &World, out: &mut Out) {
        if p.opcode == 0x028 {
            let a = f.action();
            if a.cmd_no != Some(5) || !a.cmd_arg.is_some_and(|i| TRAPPERS.contains(&i)) {
                return;
            }
            for t in &a.targets {
                for r in &t.results {
                    if r.message == Some(TOOK) {
                        self.trap = Some(Trap {
                            idx: p.idx as i64,
                            ts_ms: p.ts_ms,
                            mob_id: t.id,
                            mob_name: world.name(t.id).map(str::to_string),
                            zone_id: world.zone,
                            item: r.value.unwrap_or(0),
                        });
                    }
                }
            }
            return;
        }
        let (Some(bag), Some(slot), Some(item)) = (BAG.int(f), SLOT.int(f), ITEM.int(f)) else { return };
        if !PLATES.contains(&item) && !REFLECTORS.contains(&item) {
            self.slots.remove(&(bag, slot));
            return;
        }
        let mut a = [0u8; 24];
        for i in 0..24 {
            a[i] = ATTR[i].int(f).unwrap_or(0) as u8;
        }
        if self.slots.insert((bag, slot), (item, a)) == Some((item, a)) {
            return;
        }
        if PLATES.contains(&item) {
            let name = unpack_name(&a);
            // The plate is the trapper's shot's when it lands soon after on the mob the shot named.
            let of = self.trap.take_if(|t| {
                p.ts_ms - t.ts_ms <= TRAP_MS
                    && t.item == item
                    && t.mob_name.as_deref().is_none_or(|n| packed(n) == name)
            });
            let bf = word(&a, 20);
            out.emit(
                "soul_plates",
                Some(p),
                row! {
                    container: bag, item_index: slot, item_id: item, name: name,
                    pool_id: a[18] as i64 | (a[19] as i64) << 8,
                    level: bf & 0x7F, skill_id: (bf >> 7) & 0xFFF, fp: (bf >> 19) & 0x7F,
                    quality: (bf >> 26) & 0x3F,
                    trap_idx: of.as_ref().map(|t| t.idx), mob_id: of.as_ref().and_then(|t| t.mob_id),
                    mob_name: of.as_ref().and_then(|t| t.mob_name.clone()),
                    zone_id: of.as_ref().and_then(|t| t.zone_id),
                },
            );
        } else {
            let (w0, w1) = (word(&a, 0), word(&a, 4));
            let (skill_ids, skill_levels) = skills(&a);
            out.emit(
                "soul_reflectors",
                Some(p),
                row! {
                    container: bag, item_index: slot, item_id: item,
                    name_first: w0 & 0x3F, name_second: (w0 >> 6) & 0x3F,
                    pool_id: (w0 >> 12) & 0xFFFF,
                    exp: (w0 >> 28) & 0xF | (w1 & 0xF) << 4,
                    discipline: (w1 >> 4) & 0xFF, temperament: (w1 >> 12) & 0xF,
                    aggressiveness: (w1 >> 16) & 0xF, level: (w1 >> 20) & 0x7F,
                    skill_ids: skill_ids, skill_levels: skill_levels,
                },
            );
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use xc_core::V;
    use xc_core::combat::P;
    use xc_core::testing::{Drive, MOB, MapFields, PLAYER, drive};

    /// A Soul Plate of a level 1 Tiny Mandragora, pool 193, Beast Killer (455) at 8 FP, quality 7:
    /// IZzHvzFfIlo7 packet 1042.
    const PLATE: [u8; 24] =
        [169, 167, 119, 153, 184, 119, 100, 229, 135, 62, 254, 88, 64, 0, 0, 0, 0, 0, 193, 0, 129, 227, 64, 28];
    /// Its reflector once Defense Bonus (221) at level 1 was added: IZzHvzFfIlo7 packet 14618.
    const REFLECTOR: [u8; 24] = [0, 16, 12, 0, 0, 224, 26, 232, 134, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];

    fn item(bag: i64, slot: i64, id: i64, a: &[u8; 24]) -> (u16, MapFields) {
        let mut f = MapFields::new().int("Category", bag).int("ItemIndex", slot).int("ItemNo", id);
        for (i, &b) in a.iter().enumerate() {
            f = f.int(&format!("Attr[{i}]"), b as i64);
        }
        (0x020, f)
    }

    fn named(uid: i64, name: &str) -> (u16, MapFields) {
        let f = MapFields::new().int("UniqueNo", uid).int("ActIndex", uid & 0xFFF);
        (0x00E, f.text("Data.name", name))
    }

    fn shot(target: i64, message: i64, value: i64) -> (u16, MapFields) {
        let f = MapFields::new()
            .int(&format!("{P}actor_id"), PLAYER)
            .int(&format!("{P}cmd_no"), 5)
            .int(&format!("{P}cmd_arg"), 18721)
            .int(&format!("{P}target_count"), 1)
            .int(&format!("{P}targets[0].target_id"), target)
            .int(&format!("{P}targets[0].result_count"), 1)
            .int(&format!("{P}targets[0][0].message"), message);
        (0x028, f.int(&format!("{P}targets[0][0].value"), value))
    }

    #[test]
    fn a_plate_decodes_and_ties_to_the_trappers_target_once() {
        let steps = vec![
            named(MOB, "Tiny Mandragora"),
            shot(MOB, 515, 2477),
            item(0, 53, 2477, &PLATE),
            item(0, 53, 2477, &PLATE), // a zone-in lists it again: no row
        ];
        let out = drive(&mut Souls::default(), steps, Drive::default());
        let r = out.rows("soul_plates");
        assert_eq!(r.len(), 1);
        let get = |k| r.get(0, k);
        assert_eq!(get("name"), V::Str("TinyMandragora".into()));
        assert_eq!(
            [get("pool_id"), get("level"), get("skill_id"), get("fp"), get("quality")],
            [V::Int(193), V::Int(1), V::Int(455), V::Int(8), V::Int(7)]
        );
        assert_eq!([get("trap_idx"), get("mob_id")], [V::Int(1), V::Int(MOB)]);
        assert_eq!(get("mob_name"), V::Str("Tiny Mandragora".into()));
    }

    #[test]
    fn a_plate_of_another_name_is_not_the_shots() {
        let steps = vec![
            named(MOB, "Wild Rabbit"), // not the plate's mob
            shot(MOB, 515, 2477),
            item(0, 53, 2477, &PLATE),
        ];
        let out = drive(&mut Souls::default(), steps, Drive::default());
        assert_eq!(out.rows("soul_plates").get(0, "trap_idx"), V::Null, "the shot named another mob");
    }

    #[test]
    fn a_plate_long_after_the_shot_is_not_its() {
        let steps = vec![
            named(MOB, "Tiny Mandragora"),
            shot(MOB, 515, 2477),
            item(0, 53, 2477, &PLATE), // a minute later: carried in, not this shot's
        ];
        let out = drive(&mut Souls::default(), steps, Drive { times: Some(vec![0, 0, 60_000]), ..Drive::default() });
        assert_eq!(out.rows("soul_plates").get(0, "trap_idx"), V::Null);
    }

    #[test]
    fn a_missed_shot_arms_nothing() {
        let steps = vec![named(MOB, "Tiny Mandragora"), shot(MOB, 516, 0), item(0, 53, 2477, &PLATE)];
        let out = drive(&mut Souls::default(), steps, Drive::default());
        assert_eq!(out.rows("soul_plates").get(0, "trap_idx"), V::Null);
    }

    #[test]
    fn a_reflector_decodes_name_pool_temper_and_its_skills() {
        let steps = vec![item(0, 76, 2478, &REFLECTOR)];
        let out = drive(&mut Souls::default(), steps, Drive::default());
        let r = out.rows("soul_reflectors");
        let get = |k| r.get(0, k);
        assert_eq!(
            [get("pool_id"), get("exp"), get("discipline"), get("temperament"), get("aggressiveness"), get("level")],
            [V::Int(193), V::Int(0), V::Int(0), V::Int(14), V::Int(10), V::Int(1)]
        );
        assert_eq!(get("skill_ids"), V::Ints(vec![Some(221)]));
        assert_eq!(get("skill_levels"), V::Ints(vec![Some(1)]));
    }
}
