from __future__ import annotations

from dataclasses import dataclass
from typing import Any, TypedDict

from steamcall_tf2_identity.model.draft import ItemDraft
from steamcall_tf2_identity.model.item import Item, RecipeInput
from steamcall_tf2_identity.parsers.base import BaseParser
from steamcall_tf2_identity.parsers.tf2_common import TF2Extracted, extract_simple_attribute
from steamcall_tf2_identity.providers.base import ItemsGameItem, SchemaProvider

from .helpers import parse_amount

ATTRIBUTE_SEPARATOR = "|\x01\x02\x01\x03|\x01\x02\x01\x03|"
KILLSTREAK_FABRICATOR_DEFINDEX_TO_TIER = {6527: 1, 6523: 2, 6526: 3}

ECON_FLAG_CANNOT_TRADE = 1 << 0
ECON_ORIGIN_INVALID = -1
ECON_ORIGIN_ACHIEVEMENT = 1
ECON_ORIGIN_PURCHASED = 2
ECON_ORIGIN_FOREIGN = 15
ECON_ORIGIN_PREVIEW = 18
ECON_ORIGIN_STEAM_WORKSHOP = 19
ECON_ORIGIN_STORE_PROMOTION = 6

ATTR_CANNOT_TRADE = 153
ATTR_ALWAYS_TRADABLE = 195
ATTR_EXPIRATION_DATE = 302
ATTR_NEVER_CRAFTABLE = 449
ATTR_NON_ECONOMY = 777
ATTR_TOOL_TARGET_ITEM = 2012
ATTR_KILLSTREAK_EFFECT = 2013
ATTR_KILLSTREAK_SHEEN = 2014
ATTR_KILLSTREAK_TIER = 2025


class GCAttribute(TypedDict, total=False):
    def_index: int
    value: object
    value_bytes: object


class GCItem(TypedDict, total=False):
    attribute: list[GCAttribute]
    id: str
    def_index: int
    quantity: int
    level: int
    quality: int
    flags: int
    origin: int
    custom_name: str | None
    custom_desc: str | None
    original_id: str | None


@dataclass(frozen=True, slots=True)
class GCContext:
    origin: int
    flags: int
    attribute_ids: set[int]


class TF2GCParser(BaseParser[GCItem, TF2Extracted, GCContext]):
    def __init__(self, schema: SchemaProvider):
        super().__init__(schema)

    @staticmethod
    def _decode_varint(data: bytes, start: int) -> tuple[int, int]:
        shift = 0
        value = 0
        index = start
        while True:
            if index >= len(data) or shift >= 70:
                raise ValueError("Truncated or oversized varint")
            byte = data[index]
            if shift == 63 and byte > 1:
                raise ValueError("Overflow in varint")
            value |= (byte & 0x7F) << shift
            index += 1
            if byte < 0x80:
                return value, index
            shift += 7

    @classmethod
    def _decode_recipe_component(cls, value: object) -> dict[str, Any]:
        if isinstance(value, dict):
            if value.get("type") != "Buffer":
                return value
            value = value.get("data")
        if isinstance(value, (bytes, bytearray, list)):
            if len(value) > 65536:
                raise ValueError("Recipe component too large")
            data = bytes(value)
            index = 0
            result: dict[str, Any] = {}
            while index < len(data):
                tag, index = cls._decode_varint(data, index)
                field = tag >> 3
                wire = tag & 0x7
                if wire == 0:
                    parsed, index = cls._decode_varint(data, index)
                    if field == 1:
                        result["defIndex"] = parsed
                    elif field == 2:
                        result["itemQuality"] = parsed
                    elif field == 3:
                        result["componentFlags"] = parsed
                    elif field == 5:
                        result["numRequired"] = parsed
                    elif field == 6:
                        result["numFulfilled"] = parsed
                elif wire == 2:
                    length, index = cls._decode_varint(data, index)
                    if length > len(data) - index:
                        raise ValueError("Truncated recipe payload")
                    payload = data[index : index + length]
                    index += length
                    if field == 4:
                        result["attributesString"] = payload.decode()
                else:
                    raise ValueError(f"Unsupported protobuf wire type: {wire}")
            return result
        raise TypeError(f"Unsupported recipe component: {type(value)!r}")

    def extract(self, raw: GCItem) -> tuple[TF2Extracted, GCContext]:
        draft = ItemDraft(
            asset_id=str(raw["id"]),
            original_id=raw.get("original_id"),
            defindex=int(raw["def_index"]),
            quality=int(raw["quality"]),
            quantity=parse_amount(raw.get("quantity", 1)),
            level=raw.get("level"),
            custom_name=raw.get("custom_name"),
            custom_description=raw.get("custom_desc"),
            source="tf2_gc",
        )
        extracted = TF2Extracted(draft=draft)
        attribute_ids: set[int] = set()
        for attribute in raw.get("attribute", []):
            defindex = int(attribute["def_index"])
            attribute_ids.add(defindex)
            if 2000 <= defindex <= 2009:
                component = self._decode_recipe_component(
                    attribute.get("value") or attribute.get("value_bytes") or b""
                )
                flags = int(component.get("componentFlags", 0))
                attributes_string = str(component.get("attributesString", ""))
                attrs: dict[int, float] = {}
                if attributes_string:
                    chunks = attributes_string.split(ATTRIBUTE_SEPARATOR)
                    for index in range(0, len(chunks) - 1, 2):
                        attrs[int(chunks[index])] = float(chunks[index + 1])
                is_output = bool(flags & 1)
                if not is_output:
                    count = int(component.get("numRequired", 0)) - int(
                        component.get("numFulfilled", 0)
                    )
                    if count == 0:
                        continue
                    extracted.draft.recipe_inputs.append(
                        RecipeInput(
                            defindex=component.get("defIndex"),
                            quality=int(component.get("itemQuality", 6)),
                            quantity=count,
                            killstreak_tier=int(attrs[ATTR_KILLSTREAK_TIER])
                            if ATTR_KILLSTREAK_TIER in attrs
                            else None,
                        )
                    )
                else:
                    if ATTR_TOOL_TARGET_ITEM in attrs:
                        extracted.draft.target_defindex = int(attrs[ATTR_TOOL_TARGET_ITEM])
                    if ATTR_KILLSTREAK_SHEEN in attrs:
                        extracted.draft.sheen_id = int(attrs[ATTR_KILLSTREAK_SHEEN])
                        extracted.draft.killstreak_tier = 2
                    if ATTR_KILLSTREAK_EFFECT in attrs:
                        extracted.draft.killstreaker_id = int(attrs[ATTR_KILLSTREAK_EFFECT])
                        extracted.draft.killstreak_tier = 3
                    extracted.draft.output_defindex = int(component["defIndex"])
                    extracted.draft.output_quality = int(component.get("itemQuality", 6))
                continue
            value = attribute.get("value") if "value" in attribute else attribute.get("value_bytes")
            extract_simple_attribute(defindex, value, extracted)
        if draft.defindex in KILLSTREAK_FABRICATOR_DEFINDEX_TO_TIER:
            draft.killstreak_tier = KILLSTREAK_FABRICATOR_DEFINDEX_TO_TIER[draft.defindex]
        return (
            extracted,
            GCContext(
                origin=int(raw.get("origin", ECON_ORIGIN_INVALID)),
                flags=int(raw.get("flags", 0)),
                attribute_ids=attribute_ids,
            ),
        )

    @staticmethod
    def _has_schema_flag(name: str, schema_item: ItemsGameItem | None) -> bool:
        if schema_item is None:
            return False
        if schema_item.attributes and schema_item.attributes.get(name):
            return schema_item.attributes[name].value == "1"
        if schema_item.static_attrs and schema_item.static_attrs.get(name) == "1":
            return True
        return False

    def _is_craftable(self, schema_item: ItemsGameItem | None, context: GCContext) -> bool:
        if ATTR_ALWAYS_TRADABLE in context.attribute_ids or self._has_schema_flag(
            "always tradable", schema_item
        ):
            return True
        if ATTR_NEVER_CRAFTABLE in context.attribute_ids or self._has_schema_flag(
            "never craftable", schema_item
        ):
            return False
        if ATTR_EXPIRATION_DATE in context.attribute_ids or self._has_schema_flag(
            "expiration date", schema_item
        ):
            return False
        if context.origin in {
            ECON_ORIGIN_INVALID,
            ECON_ORIGIN_FOREIGN,
            ECON_ORIGIN_STORE_PROMOTION,
            ECON_ORIGIN_STEAM_WORKSHOP,
        }:
            return False
        return True

    def _is_tradable(
        self, schema_item: ItemsGameItem | None, draft: ItemDraft, context: GCContext
    ) -> bool:
        if ATTR_NON_ECONOMY in context.attribute_ids or self._has_schema_flag(
            "non economy", schema_item
        ):
            return False
        if ATTR_ALWAYS_TRADABLE in context.attribute_ids or self._has_schema_flag(
            "always tradable", schema_item
        ):
            return True
        if ATTR_CANNOT_TRADE in context.attribute_ids or self._has_schema_flag(
            "cannot trade", schema_item
        ):
            return False
        if context.origin in {
            ECON_ORIGIN_INVALID,
            ECON_ORIGIN_ACHIEVEMENT,
            ECON_ORIGIN_FOREIGN,
            ECON_ORIGIN_PREVIEW,
            ECON_ORIGIN_STEAM_WORKSHOP,
        }:
            return False
        if 7 <= draft.quality <= 9:
            return False
        if context.flags & ECON_FLAG_CANNOT_TRADE:
            return False
        return True

    def parse(self, extracted: TF2Extracted, context: GCContext | None = None) -> Item:
        draft = extracted.draft
        schema_item = self.schema.get_items_game_item_by_defindex(draft.defindex)
        if context is not None:
            draft.craftable = self._is_craftable(schema_item, context)
            draft.tradable = self._is_tradable(schema_item, draft, context)
        if extracted.primary_paint_color is not None:
            color = format(extracted.primary_paint_color, "x")
            draft.paint_id = 5046 if color == "1" else self.schema.get_paint_by_color(color)
        if draft.crate_series is None and schema_item and schema_item.static_attrs:
            value = schema_item.static_attrs.get("set supply crate series")
            if value is not None:
                draft.crate_series = int(value)
        # Unlimited uses describe the schema, not the number of units in this lot.
        for part in extracted.raw_part_ids:
            mapped = self.schema.get_strange_part_by_id(part)
            if mapped is not None:
                draft.strange_parts.append(mapped)
        return draft.to_item()
