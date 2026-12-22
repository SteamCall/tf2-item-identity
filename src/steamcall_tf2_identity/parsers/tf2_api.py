from __future__ import annotations

from dataclasses import dataclass
from typing import Any, TypedDict

from steamcall_tf2_identity.model.draft import ItemDraft
from steamcall_tf2_identity.model.item import Item, RecipeInput
from steamcall_tf2_identity.parsers.base import BaseParser
from steamcall_tf2_identity.parsers.tf2_common import TF2Extracted, extract_simple_attribute
from steamcall_tf2_identity.providers.base import SchemaProvider

from .helpers import parse_amount, parse_flag


class TF2APIAttribute(TypedDict, total=False):
    defindex: int
    value: str | int | float
    float_value: float
    is_output: bool
    quantity: int
    quality: int
    attributes: list[TF2APIAttribute]
    itemdef: int


class TF2APIItem(TypedDict, total=False):
    id: int
    original_id: int
    defindex: int
    level: int
    quality: int
    quantity: int
    flag_cannot_trade: bool
    flag_cannot_craft: bool
    custom_name: str
    custom_desc: str
    attributes: list[TF2APIAttribute]


@dataclass(frozen=True, slots=True)
class TF2APIContext:
    craftable: bool
    tradable: bool


class TF2APIParser(BaseParser[TF2APIItem, TF2Extracted, TF2APIContext]):
    def __init__(self, schema: SchemaProvider):
        super().__init__(schema)

    def _extract_attributes(
        self, attributes: list[TF2APIAttribute], extracted: TF2Extracted, *, depth: int = 0
    ) -> None:
        if depth > 8:
            raise ValueError("Recipe nesting exceeds eight levels")
        for attribute in attributes:
            defindex = parse_amount(attribute["defindex"])
            if 2000 <= defindex <= 2009:
                nested = TF2Extracted(draft=ItemDraft())
                self._extract_attributes(attribute.get("attributes", []), nested, depth=depth + 1)
                if not parse_flag(attribute.get("is_output", False)):
                    quantity = parse_amount(attribute.get("quantity", 1))
                    extracted.draft.recipe_inputs.append(
                        RecipeInput(
                            defindex=attribute.get("itemdef"),
                            quality=parse_amount(attribute.get("quality", 6)),
                            quantity=quantity,
                            killstreak_tier=nested.draft.killstreak_tier or None,
                        )
                    )
                else:
                    for spell in nested.draft.spells:
                        extracted.draft.spells.append(spell)
                    extracted.draft.effect_id = nested.draft.effect_id
                    extracted.draft.paintkit_id = nested.draft.paintkit_id
                    extracted.draft.wear = nested.draft.wear
                    extracted.draft.killstreak_tier = max(
                        extracted.draft.killstreak_tier,
                        nested.draft.killstreak_tier,
                    )
                    extracted.draft.sheen_id = nested.draft.sheen_id
                    extracted.draft.killstreaker_id = nested.draft.killstreaker_id
                    extracted.draft.target_defindex = nested.draft.target_defindex
                    if "itemdef" in attribute:
                        extracted.draft.output_defindex = parse_amount(attribute["itemdef"])
                    if "quality" in attribute:
                        extracted.draft.output_quality = parse_amount(attribute["quality"])
                continue

            value: Any
            if "float_value" in attribute:
                value = attribute["float_value"]
            elif "value" in attribute:
                value = attribute["value"]
            else:
                value = 0
            extract_simple_attribute(defindex, value, extracted)

    def extract(self, raw: TF2APIItem) -> tuple[TF2Extracted, TF2APIContext]:
        draft = ItemDraft(
            defindex=parse_amount(raw["defindex"]),
            quality=parse_amount(raw["quality"]),
            quantity=parse_amount(raw.get("quantity", 1)),
            asset_id=str(raw["id"]),
            original_id=str(raw.get("original_id")) if raw.get("original_id") is not None else None,
            level=raw.get("level"),
            custom_name=raw.get("custom_name"),
            custom_description=raw.get("custom_desc"),
            source="tf2_api",
        )
        extracted = TF2Extracted(draft=draft)
        self._extract_attributes(raw.get("attributes", []), extracted)
        return (
            extracted,
            TF2APIContext(
                craftable=not parse_flag(raw.get("flag_cannot_craft", False)),
                tradable=not parse_flag(raw.get("flag_cannot_trade", False)),
            ),
        )

    def parse(self, extracted: TF2Extracted, context: TF2APIContext | None = None) -> Item:
        draft = extracted.draft
        if context is not None:
            draft.craftable = context.craftable
            draft.tradable = context.tradable
        if extracted.primary_paint_color is not None:
            color = format(extracted.primary_paint_color, "x")
            draft.paint_id = 5046 if color == "1" else self.schema.get_paint_by_color(color)
        for part in extracted.raw_part_ids:
            mapped = self.schema.get_strange_part_by_id(part)
            if mapped is not None:
                draft.strange_parts.append(mapped)
        return draft.to_item()
