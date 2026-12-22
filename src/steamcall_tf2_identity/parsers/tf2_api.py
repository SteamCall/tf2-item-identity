from __future__ import annotations

from dataclasses import dataclass
from typing import Any, TypedDict

from steamcall_tf2_identity.errors import ParseError
from steamcall_tf2_identity.model.draft import ItemDraft
from steamcall_tf2_identity.model.item import Item, RecipeInput
from steamcall_tf2_identity.parsers.base import BaseParser
from steamcall_tf2_identity.parsers.tf2_common import (
    INTEGER_ATTRIBUTES,
    TF2Extracted,
    apply_schema_attributes,
    check_killstreak_tier,
    check_recipe_output_attributes,
    extract_simple_attribute,
)
from steamcall_tf2_identity.providers.base import SchemaProvider

from .helpers import get_static_crate_series, parse_amount, parse_flag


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
        self,
        attributes: list[TF2APIAttribute],
        extracted: TF2Extracted,
        budget: list[int],
        *,
        inside_component: bool = False,
    ) -> None:
        if not isinstance(attributes, list) or len(attributes) > budget[0]:
            raise ParseError("Invalid or oversized TF2 attributes")
        budget[0] -= len(attributes)
        output: TF2Extracted | None = None
        recipe_slots: set[int] = set()
        for attribute in attributes:
            defindex = parse_amount(attribute["defindex"], field="attribute defindex")
            if 2000 <= defindex <= 2009:
                if inside_component:
                    raise ParseError("Nested recipe components are unsupported by i1")
                if defindex in recipe_slots:
                    raise ParseError("Repeated TF2 recipe attribute")
                recipe_slots.add(defindex)
                nested = TF2Extracted(draft=ItemDraft())
                self._extract_attributes(
                    attribute.get("attributes", []), nested, budget, inside_component=True
                )
                if not parse_flag(attribute.get("is_output", False)):
                    if nested.observed_attribute_ids - {2025}:
                        raise ParseError("Recipe input has unsupported trait requirements")
                    quantity = parse_amount(attribute.get("quantity", 1), minimum=1)
                    extracted.draft.recipe_inputs.append(
                        RecipeInput(
                            defindex=parse_amount(attribute["itemdef"])
                            if "itemdef" in attribute
                            else None,
                            quality=parse_amount(attribute.get("quality", 6)),
                            quantity=quantity,
                            killstreak_tier=nested.draft.killstreak_tier
                            if 2025 in nested.observed_attribute_ids
                            else None,
                        )
                    )
                else:
                    if output is not None:
                        raise ParseError("Multiple recipe outputs are unsupported by i1")
                    output = nested
                    if "itemdef" in attribute:
                        extracted.draft.output_defindex = parse_amount(attribute["itemdef"])
                    if "quality" in attribute:
                        extracted.draft.output_quality = parse_amount(attribute["quality"])
                continue

            value: Any
            if defindex in INTEGER_ATTRIBUTES and "value" in attribute:
                value = attribute["value"]
            elif "float_value" in attribute:
                value = attribute["float_value"]
            elif "value" in attribute:
                value = attribute["value"]
            else:
                value = None
            extract_simple_attribute(defindex, value, extracted)
        if output is not None:
            self._apply_output(extracted, output)

    @staticmethod
    def _apply_output(extracted: TF2Extracted, output: TF2Extracted) -> None:
        check_recipe_output_attributes(output.observed_attribute_ids)
        check_killstreak_tier(output)
        extracted.draft.spells.extend(output.draft.spells)
        for field in (
            "effect_id",
            "paintkit_id",
            "wear",
            "sheen_id",
            "killstreaker_id",
            "target_defindex",
        ):
            observed = getattr(output.draft, field)
            if observed is not None:
                previous = getattr(extracted.draft, field)
                if previous is not None and observed != previous:
                    raise ParseError("Conflicting recipe output attribute")
                setattr(extracted.draft, field, observed)
        extracted.draft.killstreak_tier = max(
            extracted.draft.killstreak_tier,
            output.draft.killstreak_tier,
        )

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
        self._extract_attributes(raw.get("attributes", []), extracted, [2048])
        return (
            extracted,
            TF2APIContext(
                craftable=not parse_flag(raw.get("flag_cannot_craft", False)),
                tradable=not parse_flag(raw.get("flag_cannot_trade", False)),
            ),
        )

    def parse(self, extracted: TF2Extracted, context: TF2APIContext | None = None) -> Item:
        draft = apply_schema_attributes(extracted, self.schema)
        if draft.crate_series is None:
            draft.crate_series = get_static_crate_series(
                self.schema.get_items_game_item_by_defindex(draft.defindex)
            )
        if context is not None:
            draft.craftable = context.craftable
            draft.tradable = context.tradable
        return draft.to_item()
