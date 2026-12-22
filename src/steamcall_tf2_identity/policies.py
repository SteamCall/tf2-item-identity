from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, fields
from types import MappingProxyType
from typing import Final


@dataclass(frozen=True, slots=True)
class MatchPolicy:
    include_paint: bool = False
    include_spells: bool = False
    include_strange_parts: bool = False
    include_sheen: bool = False
    include_killstreaker: bool = False
    include_craft_number: bool = False
    low_craft_max: int | None = None
    include_uses: bool = False
    include_recipe_inputs: bool = False
    include_quantity: bool = False
    include_tradable: bool = True
    include_craftable: bool = True
    include_custom_text: bool = False
    include_asset_id: bool = False

    def __post_init__(self) -> None:
        for field in fields(self):
            if field.name != "low_craft_max" and type(getattr(self, field.name)) is not bool:
                raise ValueError(f"{field.name} must be a bool")
        limit = self.low_craft_max
        if limit is not None and (type(limit) is not int or not 0 <= limit <= 4294967295):
            raise ValueError("Invalid craft number threshold")


VARIANT_V1: Final[MatchPolicy] = MatchPolicy(
    include_paint=True,
    include_spells=True,
    include_strange_parts=True,
    include_sheen=True,
    include_killstreaker=True,
    include_recipe_inputs=True,
    include_tradable=False,
)

PRICING: Final[MatchPolicy] = MatchPolicy()
LISTING: Final[MatchPolicy] = MatchPolicy()
BOT_MATCH: Final[MatchPolicy] = MatchPolicy(
    include_paint=True,
    include_sheen=True,
    include_killstreaker=True,
    include_craft_number=True,
    low_craft_max=100,
)
FULL_TRADE: Final[MatchPolicy] = MatchPolicy(
    include_paint=True,
    include_spells=True,
    include_strange_parts=True,
    include_sheen=True,
    include_killstreaker=True,
    include_craft_number=True,
    include_uses=True,
    include_recipe_inputs=True,
)
EXACT_INSTANCE: Final[MatchPolicy] = MatchPolicy(
    include_paint=True,
    include_spells=True,
    include_strange_parts=True,
    include_sheen=True,
    include_killstreaker=True,
    include_craft_number=True,
    include_uses=True,
    include_recipe_inputs=True,
    include_asset_id=True,
)

POLICIES: Final[Mapping[str, MatchPolicy]] = MappingProxyType(
    {
        "pricing": PRICING,
        "tf2_variant@1": VARIANT_V1,
        "listing": LISTING,
        "bot_match": BOT_MATCH,
        "full_trade": FULL_TRADE,
        "exact_instance": EXACT_INSTANCE,
    }
)
