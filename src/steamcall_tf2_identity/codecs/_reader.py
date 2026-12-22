"""Shared strict reader. Do not assign fields until their tokens have been checked."""

from __future__ import annotations

import re
from typing import Any

from ..errors import ParseError
from ..model.item import Item, ItemCore, ItemExtra, RecipeInput, SpellRef

MAX_LENGTH = 16_384
_BASE = {
    "u": "effect_id",
    "pk": "paintkit_id",
    "w": "wear",
    "kt-": "killstreak_tier",
    "td-": "target_defindex",
    "c": "crate_series",
    "od-": "output_defindex",
    "oq-": "output_quality",
    "eq-": "elevated_quality",
}
_EXTRA = {
    "p-": "paint_id",
    "ks-": "sheen_id",
    "ke-": "killstreaker_id",
    "cn-": "craft_number",
    "ur-": "uses_remaining",
    "ut-": "uses_total",
    "q-": "quantity",
}
_SKU = {k: v for k, v in _BASE.items() if k != "eq-"} | {
    "p": "paint_id",
    "ks-": "sheen_id",
    "ke-": "killstreaker_id",
    "n": "craft_number",
}
_FLAGS = {
    "a": ("australium", True),
    "nc": ("craftable", False),
    "nt": ("tradable", False),
    "f": ("festivized", True),
}
_SKU_FLAGS = {
    "australium": ("australium", True),
    "uncraftable": ("craftable", False),
    "untradable": ("tradable", False),
    "festive": ("festivized", True),
    "strange": ("elevated_quality", 11),
}
_SCALAR = re.compile(r"([a-z]+-?)([0-9]{1,10})")
_EXTRA_FIELDS = frozenset(ItemExtra.__dataclass_fields__)


def _number(text: str) -> int:
    if not text.isascii() or not text.isdecimal() or len(text) > 10:
        raise ParseError("Expected an unsigned decimal integer of at most 10 digits")
    return int(text)


def _recipe(text: str) -> RecipeInput:
    parts = text.split("~")
    if len(parts) != 4:
        raise ParseError("A recipe input needs four components")
    d, q, count, tier = parts
    return RecipeInput(
        _number(q),
        _number(count),
        None if d == "x" else _number(d),
        None if tier == "x" else _number(tier),
    )


def _spell(text: str) -> SpellRef:
    idx, _, value = text.partition(".")
    return SpellRef(_number(idx), _number(value))


def read(
    text: str, *, sku: bool = False, strict: bool = True, ignored: list[None] | None = None
) -> Item:
    """Parse a key without its version prefix, or a complete SKU."""
    if not isinstance(text, str) or not text or len(text) > MAX_LENGTH or not text.isascii():
        raise ParseError("Expected bounded ASCII input")
    base, sep, extras = text.partition("@")
    if sep and (sku or not extras or "@" in extras):
        raise ParseError("Unexpected or empty extras section")
    header = base.split(";")
    if len(header) < 2 or len(header) > 32:
        raise ParseError("Invalid header or token count")
    defindex, quality = map(_number, header[:2])
    if len(header) == 2 and not extras:
        return Item(ItemCore(defindex, quality))
    value: Any
    fields: dict[str, Any] = {}
    for section, tokens in ((False, header[2:]), (True, extras.split(";") if extras else [])):
        if len(tokens) > 32:
            raise ParseError("Too many tokens")
        for token in tokens:
            flag = None if section else (_SKU_FLAGS if sku else _FLAGS).get(token)
            if flag is not None:
                field, value = flag
            elif section and token.startswith(("sp-", "pt-", "ri-")):
                values = token[3:].split(",")
                if len(values) > 128:
                    raise ParseError("Too many repeated values")
                if token.startswith("sp-"):
                    field, value = "spells", tuple(map(_spell, values))
                elif token.startswith("pt-"):
                    field, value = "strange_parts", tuple(map(_number, values))
                else:
                    field, value = "recipe_inputs", tuple(map(_recipe, values))
            else:
                match = _SCALAR.fullmatch(token)
                mapping = _SKU if sku else (_EXTRA if section else _BASE)
                if match is None or match[1] not in mapping:
                    if sku and not strict and token:
                        if ignored is not None:
                            ignored.append(None)
                        continue
                    raise ParseError("Unsupported or malformed token")
                field, value = mapping[match[1]], int(match[2])
            if field in fields:
                raise ParseError(f"Duplicate field: {field}")
            fields[field] = value
    extra = {field: fields.pop(field) for field in _EXTRA_FIELDS.intersection(fields)}
    return Item(ItemCore(defindex, quality, **fields), ItemExtra(**extra))
