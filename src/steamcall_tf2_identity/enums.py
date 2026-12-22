from __future__ import annotations

from enum import IntEnum


class Quality(IntEnum):
    NORMAL = 0
    GENUINE = 1
    VINTAGE = 3
    UNUSUAL = 5
    UNIQUE = 6
    COMMUNITY = 7
    DEVELOPER = 8
    SELF_MADE = 9
    STRANGE = 11
    HAUNTED = 13
    COLLECTORS = 14
    DECORATED_WEAPON = 15


class KillstreakTier(IntEnum):
    NONE = 0
    BASIC = 1
    SPECIALIZED = 2
    PROFESSIONAL = 3


class Wear(IntEnum):
    FACTORY_NEW = 1
    MINIMAL_WEAR = 2
    FIELD_TESTED = 3
    WELL_WORN = 4
    BATTLE_SCARRED = 5


QUALITY_NAMES: dict[int, str] = {
    Quality.NORMAL: "Normal",
    Quality.GENUINE: "Genuine",
    Quality.VINTAGE: "Vintage",
    Quality.UNUSUAL: "Unusual",
    Quality.UNIQUE: "Unique",
    Quality.COMMUNITY: "Community",
    Quality.DEVELOPER: "Valve",
    Quality.SELF_MADE: "Self-Made",
    Quality.STRANGE: "Strange",
    Quality.HAUNTED: "Haunted",
    Quality.COLLECTORS: "Collector's",
    Quality.DECORATED_WEAPON: "Decorated Weapon",
}

QUALITY_IDS_BY_NAME: dict[str, int] = {
    value.lower(): int(key) for key, value in QUALITY_NAMES.items()
}

KILLSTREAK_TIER_NAMES: dict[int, str] = {
    KillstreakTier.BASIC: "Killstreak",
    KillstreakTier.SPECIALIZED: "Specialized Killstreak",
    KillstreakTier.PROFESSIONAL: "Professional Killstreak",
}

WEAR_NAMES: dict[int, str] = {
    Wear.FACTORY_NEW: "Factory New",
    Wear.MINIMAL_WEAR: "Minimal Wear",
    Wear.FIELD_TESTED: "Field-Tested",
    Wear.WELL_WORN: "Well-Worn",
    Wear.BATTLE_SCARRED: "Battle Scarred",
}

WEAR_IDS_BY_NAME: dict[str, int] = {value.lower(): int(key) for key, value in WEAR_NAMES.items()}
