from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import Any

from steamcall_tf2_identity.model.draft import ItemDraft


@dataclass(slots=True)
class TF2Extracted:
    draft: ItemDraft
    primary_paint_color: int | None = None
    secondary_paint_color: int | None = None
    raw_part_ids: list[int] = field(default_factory=list)


_SIMPLE_SPELL_DEFINDEXES = {1004, 1005, 1006, 1007, 1008, 1009}


def _as_bytes(value: Any) -> bytes:
    if isinstance(value, bytes):
        return value
    if isinstance(value, bytearray):
        return bytes(value)
    if isinstance(value, list):
        return bytes(value)
    if isinstance(value, dict) and value.get("type") == "Buffer":
        return bytes(value.get("data", []))
    raise TypeError(f"Unsupported byte value: {type(value)!r}")


def read_float_le(value: Any) -> float:
    if isinstance(value, int | float):
        return float(value)
    raw = _as_bytes(value)
    return float(struct.unpack("<f", raw[:4])[0])


def read_uint32_le(value: Any) -> int:
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    raw = _as_bytes(value)
    return int(struct.unpack("<I", raw[:4])[0])


def extract_simple_attribute(defindex: int, value: Any, extracted: TF2Extracted) -> None:
    draft = extracted.draft
    if defindex == 142:
        extracted.primary_paint_color = int(read_float_le(value))
    elif defindex == 187:
        draft.crate_series = round(read_float_le(value))
    elif defindex == 261:
        extracted.secondary_paint_color = int(read_float_le(value))
    elif defindex in {380, 382, 384}:
        extracted.raw_part_ids.append(round(read_float_le(value)))
    elif defindex in {214, 294, 494}:
        if draft.quality != 11:
            draft.mark_elevated_strange()
    elif defindex == 134:
        draft.effect_id = int(read_float_le(value))
    elif defindex == 2041:
        draft.effect_id = read_uint32_le(value)
    elif defindex == 2053:
        draft.festivized = read_float_le(value) > 0
    elif defindex in _SIMPLE_SPELL_DEFINDEXES:
        draft.spells.append(
            __import__("steamcall_tf2_identity.model.item", fromlist=["SpellRef"]).SpellRef(
                defindex, int(read_float_le(value))
            )
        )
    elif defindex == 2012:
        draft.target_defindex = int(read_float_le(value))
    elif defindex == 2013:
        draft.killstreaker_id = int(read_float_le(value))
        draft.killstreak_tier = 3
    elif defindex == 2014:
        draft.sheen_id = int(read_float_le(value))
        draft.killstreak_tier = max(draft.killstreak_tier, 2)
    elif defindex == 2025:
        draft.killstreak_tier = max(draft.killstreak_tier, int(read_float_le(value)))
    elif defindex == 2027:
        draft.australium = read_float_le(value) > 0
    elif defindex == 725:
        raw = read_float_le(value)
        draft.wear = 1 if raw == 0 else round(raw / 0.2)
    elif defindex == 834:
        draft.paintkit_id = read_uint32_le(value)
