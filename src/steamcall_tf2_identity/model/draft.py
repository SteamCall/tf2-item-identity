from __future__ import annotations

from dataclasses import dataclass, field

from steamcall_tf2_identity.model.item import (
    Item,
    ItemCore,
    ItemExtra,
    ItemMeta,
    RecipeInput,
    SpellRef,
)

KILLSTREAK_OUTPUT_DEFINDEX_TO_TIER = {
    6527: 1,
    6523: 2,
    6526: 3,
}


@dataclass(slots=True)
class ItemDraft:
    defindex: int = -1
    quality: int = -1
    craftable: bool = True
    tradable: bool = True
    australium: bool = False
    festivized: bool = False
    killstreak_tier: int = 0
    effect_id: int | None = None
    paintkit_id: int | None = None
    wear: int | None = None
    target_defindex: int | None = None
    output_defindex: int | None = None
    output_quality: int | None = None
    elevated_quality: int | None = None
    crate_series: int | None = None
    paint_id: int | None = None
    spells: list[SpellRef] = field(default_factory=list)
    strange_parts: list[int] = field(default_factory=list)
    sheen_id: int | None = None
    killstreaker_id: int | None = None
    craft_number: int | None = None
    uses_remaining: int | None = None
    uses_total: int | None = None
    recipe_inputs: list[RecipeInput] = field(default_factory=list)
    quantity: int = 1
    asset_id: str | None = None
    original_id: str | None = None
    level: int | None = None
    custom_name: str | None = None
    custom_description: str | None = None
    source: str | None = None
    market_definition_alias: bool = False

    @classmethod
    def from_item(cls, item: Item) -> ItemDraft:
        data = item.to_flat_dict()
        draft = cls(
            defindex=int(data["defindex"]),
            quality=int(data["quality"]),
            craftable=bool(data.get("craftable", True)),
            tradable=bool(data.get("tradable", True)),
            australium=bool(data.get("australium", False)),
            festivized=bool(data.get("festivized", False)),
            killstreak_tier=int(data.get("killstreak_tier", 0)),
            effect_id=data.get("effect_id"),
            paintkit_id=data.get("paintkit_id"),
            wear=data.get("wear"),
            target_defindex=data.get("target_defindex"),
            output_defindex=data.get("output_defindex"),
            output_quality=data.get("output_quality"),
            elevated_quality=data.get("elevated_quality"),
            crate_series=data.get("crate_series"),
            paint_id=data.get("paint_id"),
            sheen_id=data.get("sheen_id"),
            killstreaker_id=data.get("killstreaker_id"),
            craft_number=data.get("craft_number"),
            uses_remaining=data.get("uses_remaining"),
            uses_total=data.get("uses_total"),
            quantity=int(data.get("quantity", 1)),
            asset_id=data.get("asset_id"),
            original_id=data.get("original_id"),
            level=data.get("level"),
            custom_name=data.get("custom_name"),
            custom_description=data.get("custom_description"),
            source=data.get("source"),
            market_definition_alias=item.meta.market_definition_alias,
        )
        draft.spells = list(data.get("spells", ()))
        draft.strange_parts = list(data.get("strange_parts", ()))
        draft.recipe_inputs = list(data.get("recipe_inputs", ()))
        return draft

    def mark_elevated_strange(self) -> None:
        self.elevated_quality = 11

    def to_item(self) -> Item:
        killstreak_tier = self.killstreak_tier
        if killstreak_tier == 0 and self.output_defindex in KILLSTREAK_OUTPUT_DEFINDEX_TO_TIER:
            killstreak_tier = KILLSTREAK_OUTPUT_DEFINDEX_TO_TIER[self.output_defindex]
        return Item(
            core=ItemCore(
                defindex=self.defindex,
                quality=self.quality,
                craftable=self.craftable,
                tradable=self.tradable,
                australium=self.australium,
                festivized=self.festivized,
                killstreak_tier=killstreak_tier,
                effect_id=self.effect_id,
                paintkit_id=self.paintkit_id,
                wear=self.wear,
                target_defindex=self.target_defindex,
                output_defindex=self.output_defindex,
                output_quality=self.output_quality,
                elevated_quality=self.elevated_quality,
                crate_series=self.crate_series,
            ),
            extra=ItemExtra(
                paint_id=self.paint_id,
                spells=tuple(self.spells),
                strange_parts=tuple(self.strange_parts),
                sheen_id=self.sheen_id,
                killstreaker_id=self.killstreaker_id,
                craft_number=self.craft_number,
                uses_remaining=self.uses_remaining,
                uses_total=self.uses_total,
                recipe_inputs=tuple(self.recipe_inputs),
                quantity=self.quantity,
            ),
            meta=ItemMeta(
                asset_id=self.asset_id,
                original_id=self.original_id,
                level=self.level,
                custom_name=self.custom_name,
                custom_description=self.custom_description,
                source=self.source,
                market_definition_alias=self.market_definition_alias,
            ),
        )
