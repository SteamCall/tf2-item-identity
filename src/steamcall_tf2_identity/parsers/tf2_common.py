from __future__ import annotations

import math
import re
import struct
from dataclasses import dataclass, field, replace
from decimal import Decimal, InvalidOperation
from typing import Any

from steamcall_tf2_identity.errors import ParseError
from steamcall_tf2_identity.model.draft import ItemDraft
from steamcall_tf2_identity.model.item import SpellRef
from steamcall_tf2_identity.providers.base import SchemaProvider

from .helpers import parse_amount, require_schema_id


@dataclass(slots=True)
class TF2Extracted:
    draft: ItemDraft
    primary_paint_color: int | None = None
    secondary_paint_color: int | None = None
    raw_part_ids: list[int] = field(default_factory=list)
    observed_attribute_ids: set[int] = field(default_factory=set)
    has_recipe_output: bool = False
    explicit_killstreak_tier: int | None = None


_SIMPLE_SPELL_DEFINDEXES = {1004, 1005, 1006, 1007, 1008, 1009}
_DECIMAL = re.compile(r"[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")
_MODELED_ATTRIBUTES = {
    134,
    142,
    187,
    214,
    229,
    261,
    294,
    380,
    382,
    384,
    494,
    725,
    834,
    2012,
    2013,
    2014,
    2025,
    2027,
    2041,
    2053,
} | _SIMPLE_SPELL_DEFINDEXES
INTEGER_ATTRIBUTES = frozenset({229, 834, 2027, 2041})
_RECIPE_OUTPUT_ATTRIBUTES = {134, 725, 834, 2012, 2013, 2014, 2025, 2041} | _SIMPLE_SPELL_DEFINDEXES


def decode_bytes(value: object, limit: int) -> bytes:
    if isinstance(value, dict) and value.get("type") == "Buffer":
        value = value.get("data")
    if not isinstance(value, (bytes, bytearray, list)) or len(value) > limit:
        raise ParseError("Invalid binary attribute size or representation")
    if isinstance(value, list) and any(
        type(byte) is not int or not 0 <= byte <= 255 for byte in value
    ):
        raise ParseError("Invalid binary attribute byte")
    return bytes(value)


def _four_bytes(value: object) -> bytes:
    data = decode_bytes(value, 4)
    if len(data) != 4:
        raise ParseError("Expected a four-byte attribute")
    return data


def read_float_le(value: Any) -> float:
    if type(value) in (int, float):
        result = float(value)
    elif isinstance(value, str) and len(value) <= 32 and _DECIMAL.fullmatch(value):
        result = float(value)
    else:
        result = float(struct.unpack("<f", _four_bytes(value))[0])
    if not math.isfinite(result):
        raise ParseError("Expected a finite float attribute")
    return result


def read_uint32_le(value: Any) -> int:
    if isinstance(value, (bytes, bytearray, list, dict)):
        return int(struct.unpack("<I", _four_bytes(value))[0])
    return parse_amount(value, field="attribute")


def read_float_uint(value: object) -> int:
    if isinstance(value, str) and len(value) <= 32 and _DECIMAL.fullmatch(value):
        try:
            exact = Decimal(value)
        except InvalidOperation:
            raise ParseError("Invalid decimal attribute") from None
        if exact > 4294967295 or exact != exact.to_integral_value():
            raise ParseError("Expected an unsigned integral decimal attribute")
        return int(exact)
    number = read_float_le(value)
    if not number.is_integer():
        raise ParseError("Expected an integral float attribute")
    return parse_amount(int(number), field="attribute")


def _read_stored_uint(value: object) -> int:
    # Older providers can expose a decoded integer as a float instead of raw bytes.
    if isinstance(value, (bytes, bytearray, list, dict)):
        return read_uint32_le(value)
    return read_float_uint(value)


def apply_schema_attributes(extracted: TF2Extracted, schema: SchemaProvider) -> ItemDraft:
    check_killstreak_tier(extracted)
    draft = replace(extracted.draft, strange_parts=list(extracted.draft.strange_parts))
    if extracted.primary_paint_color is not None:
        color = format(extracted.primary_paint_color, "x")
        draft.paint_id = (
            5046 if color == "1" else require_schema_id(schema.get_paint_by_color(color), "paint")
        )
    for part in extracted.raw_part_ids:
        draft.strange_parts.append(
            require_schema_id(schema.get_strange_part_by_id(part), "Strange Part")
        )
    return draft


def check_killstreak_tier(extracted: TF2Extracted) -> None:
    tier = extracted.explicit_killstreak_tier
    if tier is not None and tier != extracted.draft.killstreak_tier:
        raise ParseError("Conflicting killstreak tier and attributes")


def check_recipe_output_attributes(attributes: set[int]) -> None:
    if attributes & _MODELED_ATTRIBUTES - _RECIPE_OUTPUT_ATTRIBUTES:
        raise ParseError("Recipe output has unrepresented attributes")


def extract_simple_attribute(defindex: int, value: Any, extracted: TF2Extracted) -> None:
    if defindex not in _MODELED_ATTRIBUTES:
        return
    if defindex in extracted.observed_attribute_ids:
        raise ParseError("Repeated TF2 attribute")
    extracted.observed_attribute_ids.add(defindex)
    draft = extracted.draft
    if defindex == 142:
        extracted.primary_paint_color = read_float_uint(value)
    elif defindex == 187:
        draft.crate_series = read_float_uint(value)
    elif defindex == 229:
        draft.craft_number = _read_stored_uint(value)
    elif defindex == 261:
        extracted.secondary_paint_color = read_float_uint(value)
    elif defindex in {380, 382, 384}:
        extracted.raw_part_ids.append(read_float_uint(value))
    elif defindex in {214, 294, 494}:
        if draft.quality != 11:
            draft.mark_elevated_strange()
    elif defindex in {134, 2041}:
        effect = read_float_uint(value) if defindex == 134 else read_uint32_le(value)
        if draft.effect_id is not None and draft.effect_id != effect:
            raise ParseError("Conflicting unusual effect attributes")
        draft.effect_id = effect
    elif defindex == 2053:
        draft.festivized = _attribute_flag(value)
    elif defindex in _SIMPLE_SPELL_DEFINDEXES:
        draft.spells.append(SpellRef(defindex, read_float_uint(value)))
    elif defindex == 2012:
        draft.target_defindex = read_float_uint(value)
    elif defindex == 2013:
        draft.killstreaker_id = read_float_uint(value)
        draft.killstreak_tier = 3
    elif defindex == 2014:
        draft.sheen_id = read_float_uint(value)
        draft.killstreak_tier = max(draft.killstreak_tier, 2)
    elif defindex == 2025:
        tier = read_float_uint(value)
        if tier > 3:
            raise ParseError("Invalid killstreak tier")
        extracted.explicit_killstreak_tier = tier
        draft.killstreak_tier = max(draft.killstreak_tier, tier)
    elif defindex == 2027:
        flag = _read_stored_uint(value)
        if flag not in (0, 1):
            raise ParseError("Expected a zero or one flag attribute")
        draft.australium = bool(flag)
    elif defindex == 725:
        raw = read_float_le(value)
        if not 0 <= raw <= 1:
            raise ParseError("Wear outside the supported range")
        draft.wear = max(1, round(raw * 5))
    elif defindex == 834:
        draft.paintkit_id = read_uint32_le(value)


def _attribute_flag(value: object) -> bool:
    number = read_float_uint(value)
    if number not in (0, 1):
        raise ParseError("Expected a zero or one flag attribute")
    return bool(number)
