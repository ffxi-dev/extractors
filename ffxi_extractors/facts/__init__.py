"""Every derived fact: ClickHouse SQL over the extractors' tables and each other's, run after them in the
same job, or over every capture at once by a rebuild."""

from ffxi_extractors.facts.aggro import Aggro, AggroPasses
from ffxi_extractors.facts.bestiary import Bestiary
from ffxi_extractors.facts.bestiary_looks import BestiaryLooks
from ffxi_extractors.facts.bestiary_mobs import BestiaryMobs
from ffxi_extractors.facts.capture_finds import CaptureFinds
from ffxi_extractors.facts.checks import CheckResults
from ffxi_extractors.facts.exp_kills import ExpKills
from ffxi_extractors.facts.magic import MagicCasts
from ffxi_extractors.facts.melee import Melee
from ffxi_extractors.facts.mob_events import MobEvents
from ffxi_extractors.facts.model_actions import ModelActions
from ffxi_extractors.facts.named_entities import NamedEntities
from ffxi_extractors.facts.npc_events import NpcEvents
from ffxi_extractors.facts.npc_shops import NpcShops
from ffxi_extractors.facts.npc_trades import NpcTrades
from ffxi_extractors.facts.quickdraw import QuickdrawShots
from ffxi_extractors.facts.recipes import Recipes
from ffxi_extractors.facts.soul_readings import SoulReadings
from ffxi_extractors.facts.steals import Steals
from ffxi_extractors.facts.tp_uses import TpUses

DERIVED = (
    NamedEntities,
    Bestiary,
    BestiaryMobs,
    Melee,
    TpUses,
    Steals,
    QuickdrawShots,
    CheckResults,
    MagicCasts,
    MobEvents,
    ModelActions,
    ExpKills,
    BestiaryLooks,
    Aggro,
    AggroPasses,
    NpcEvents,
    NpcTrades,
    NpcShops,
    SoulReadings,
    Recipes,
    CaptureFinds,
)  # each after the units it reads
