from __future__ import annotations

from dataclasses import dataclass
from typing import Any, TypedDict

from steamcall_tf2_identity.errors import ParseError
from steamcall_tf2_identity.model.draft import ItemDraft
from steamcall_tf2_identity.model.item import Item, RecipeInput
from steamcall_tf2_identity.parsers.base import BaseParser
from steamcall_tf2_identity.parsers.tf2_common import (
    TF2Extracted,
    apply_schema_attributes,
    check_recipe_output_attributes,
    decode_bytes,
    extract_simple_attribute,
    read_float_uint,
)
from steamcall_tf2_identity.providers.base import ItemsGameItem, SchemaProvider

from .helpers import parse_amount

ATTRIBUTE_SEPARATOR = "|\x01\x02\x01\x03|\x01\x02\x01\x03|"
_RECIPE_FIELDS = {
    1: "defIndex",
    2: "itemQuality",
    3: "componentFlags",
    4: "attributesString",
    5: "numRequired",
    6: "numFulfilled",
}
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
                raise ParseError("Truncated or oversized varint")
            byte = data[index]
            if shift == 63 and byte > 1:
                raise ParseError("Overflow in varint")
            value |= (byte & 0x7F) << shift
            index += 1
            if byte < 0x80:
                return value, index
            shift += 7

    @classmethod
    def _decode_recipe_component(cls, value: object) -> dict[str, Any]:
        if isinstance(value, dict) and "type" not in value:
            return value
        data = decode_bytes(value, 65536)
        index = 0
        result: dict[str, Any] = {}
        while index < len(data):
            tag, index = cls._decode_varint(data, index)
            field = tag >> 3
            wire = tag & 0x7
            name = _RECIPE_FIELDS.get(field)
            if not 1 <= field < 2**29 or (
                name and (name in result or wire != (2 if field == 4 else 0))
            ):
                raise ParseError("Invalid or repeated recipe field")
            if wire == 0:
                parsed, index = cls._decode_varint(data, index)
                if name:
                    result[name] = parsed
            elif wire == 2:
                length, index = cls._decode_varint(data, index)
                if length > len(data) - index:
                    raise ParseError("Truncated recipe payload")
                if name:
                    result[name] = data[index : index + length].decode()
                index += length
            else:
                raise ParseError("Unsupported recipe wire type")
        return result

    def extract(self, raw: GCItem) -> tuple[TF2Extracted, GCContext]:
        draft = ItemDraft(
            asset_id=str(raw["id"]),
            original_id=raw.get("original_id"),
            defindex=parse_amount(raw["def_index"], field="defindex"),
            quality=parse_amount(raw["quality"], field="quality"),
            quantity=parse_amount(raw.get("quantity", 1)),
            level=raw.get("level"),
            custom_name=raw.get("custom_name"),
            custom_description=raw.get("custom_desc"),
            source="tf2_gc",
        )
        extracted = TF2Extracted(draft=draft)
        attribute_ids: set[int] = set()
        attributes = raw.get("attribute", [])
        if not isinstance(attributes, list) or len(attributes) > 2048:
            raise ParseError("Invalid or oversized GC attributes")
        for attribute in attributes:
            defindex = parse_amount(attribute["def_index"], field="attribute defindex")
            value = attribute.get("value_bytes", attribute.get("value"))
            if defindex in attribute_ids and 2000 <= defindex <= 2009:
                raise ParseError("Repeated GC recipe attribute")
            attribute_ids.add(defindex)
            if 2000 <= defindex <= 2009:
                component = self._decode_recipe_component(value)
                flags = parse_amount(component.get("componentFlags", 0), field="component flags")
                attributes_string = component.get("attributesString", "")
                if not isinstance(attributes_string, str) or len(attributes_string) > 65536:
                    raise ParseError("Invalid or oversized recipe attribute list")
                attrs: dict[int, str] = {}
                if attributes_string:
                    chunks = attributes_string.split(ATTRIBUTE_SEPARATOR)
                    if len(chunks) % 2:
                        raise ParseError("Unpaired recipe attribute")
                    for attr_id, attr_value in zip(chunks[::2], chunks[1::2], strict=True):
                        attr = parse_amount(attr_id, field="recipe attribute")
                        if attr in attrs or not attr_value:
                            raise ParseError("Empty or repeated recipe attribute")
                        attrs[attr] = attr_value
                is_output = bool(flags & 1)
                if not is_output:
                    if attrs.keys() - {ATTR_KILLSTREAK_TIER}:
                        raise ParseError("Recipe input has unsupported trait requirements")
                    count = parse_amount(
                        component.get("numRequired"), field="ingredient count", minimum=1
                    )
                    fulfilled = parse_amount(
                        component.get("numFulfilled", 0), field="fulfilled count"
                    )
                    if fulfilled > count:
                        raise ParseError("Fulfilled count exceeds recipe requirement")
                    extracted.draft.recipe_inputs.append(
                        RecipeInput(
                            defindex=parse_amount(component["defIndex"])
                            if "defIndex" in component
                            else None,
                            quality=parse_amount(component.get("itemQuality", 6)),
                            quantity=count,
                            killstreak_tier=read_float_uint(attrs[ATTR_KILLSTREAK_TIER])
                            if ATTR_KILLSTREAK_TIER in attrs
                            else None,
                        )
                    )
                else:
                    if extracted.has_recipe_output:
                        raise ParseError("Multiple recipe outputs are unsupported by i1")
                    extracted.has_recipe_output = True
                    check_recipe_output_attributes(set(attrs))
                    for attr, attr_value in attrs.items():
                        extract_simple_attribute(attr, attr_value, extracted)
                    extracted.draft.output_defindex = parse_amount(component["defIndex"])
                    extracted.draft.output_quality = parse_amount(component.get("itemQuality", 6))
                continue
            extract_simple_attribute(defindex, value, extracted)
        if draft.defindex in KILLSTREAK_FABRICATOR_DEFINDEX_TO_TIER:
            draft.killstreak_tier = KILLSTREAK_FABRICATOR_DEFINDEX_TO_TIER[draft.defindex]
        return (
            extracted,
            GCContext(
                origin=(
                    ECON_ORIGIN_INVALID
                    if "origin" not in raw or raw["origin"] == ECON_ORIGIN_INVALID
                    else parse_amount(raw["origin"], field="origin")
                ),
                flags=parse_amount(raw.get("flags", 0), field="flags"),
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
        draft = apply_schema_attributes(extracted, self.schema)
        schema_item = self.schema.get_items_game_item_by_defindex(draft.defindex)
        if context is not None:
            draft.craftable = self._is_craftable(schema_item, context)
            draft.tradable = self._is_tradable(schema_item, draft, context)
        if draft.crate_series is None and schema_item and schema_item.static_attrs:
            value = schema_item.static_attrs.get("set supply crate series")
            if value is not None:
                draft.crate_series = parse_amount(value, field="crate series")
        # Unlimited uses describe the schema, not the number of units in this lot.
        return draft.to_item()
