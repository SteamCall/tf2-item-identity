from __future__ import annotations

from typing import Any, TypedDict

from steamcall_tf2_identity.errors import ParseError
from steamcall_tf2_identity.model.draft import ItemDraft
from steamcall_tf2_identity.model.item import Item
from steamcall_tf2_identity.parsers.base import BaseParser
from steamcall_tf2_identity.parsers.helpers import parse_recipe_inputs, resolve_spell_names
from steamcall_tf2_identity.providers.base import SchemaProvider

from .helpers import parse_amount, parse_flag


def _id(field: _IdName | None) -> int | None:
    return field["id"] if field is not None else None


class _IdName(TypedDict):
    id: int
    name: str


class _ColorIdName(_IdName, total=False):
    color: str


class _Recipe(TypedDict, total=False):
    inputItems: list[dict[str, object]]
    outputItem: dict[str, Any] | None
    targetItem: dict[str, Any] | None


class BptfItem(TypedDict, total=False):
    appid: int
    baseName: str
    defindex: int
    id: str
    originalId: str
    quality: _ColorIdName
    elevatedQuality: _ColorIdName
    texture: _IdName
    particle: _IdName
    tradable: bool
    australium: bool
    festivized: bool
    craftable: bool
    quantity: int
    killstreakTier: int
    spells: list[dict[str, str]]
    wearTier: _IdName
    recipe: _Recipe
    sheen: _IdName
    killstreaker: _IdName
    crateSeries: int
    paint: _ColorIdName
    level: int
    strangeParts: list[dict[str, Any]]
    craftNumber: int


class BptfParser(BaseParser[BptfItem, ItemDraft, None]):
    def __init__(self, schema: SchemaProvider):
        super().__init__(schema)

    def extract(self, raw: BptfItem) -> ItemDraft:
        if raw.get("appid", 440) != 440:
            raise ParseError("Expected TF2 item")
        recipe = raw.get("recipe") or {}
        target = recipe.get("targetItem") or {}
        target_source = target.get("_source") or {}
        output = recipe.get("outputItem") or {}
        strange_parts = raw.get("strangeParts") or []
        draft = ItemDraft(
            asset_id=raw.get("id") or None,
            original_id=raw.get("originalId") or None,
            level=raw.get("level"),
            defindex=parse_amount(raw["defindex"], field="defindex"),
            quality=parse_amount(raw["quality"]["id"], field="quality"),
            elevated_quality=_id(raw.get("elevatedQuality")),
            craftable=parse_flag(raw.get("craftable", False)),
            tradable=parse_flag(raw.get("tradable", False)),
            australium=parse_flag(raw.get("australium", False)),
            festivized=parse_flag(raw.get("festivized", False)),
            effect_id=_id(raw.get("particle")),
            wear=_id(raw.get("wearTier")),
            paint_id=_id(raw.get("paint")),
            killstreak_tier=parse_amount(raw.get("killstreakTier", 0), field="killstreak tier"),
            sheen_id=_id(raw.get("sheen")),
            killstreaker_id=_id(raw.get("killstreaker")),
            paintkit_id=_id(raw.get("texture")),
            quantity=parse_amount(raw.get("quantity", 1)),
            output_defindex=output.get("defindex"),
            output_quality=(output.get("quality") or {}).get("id"),
            target_defindex=target_source.get("defindex"),
            crate_series=raw.get("crateSeries"),
            craft_number=raw.get("craftNumber"),
            source="bptf",
        )
        draft.strange_parts = [
            parse_amount(part["killEater"]["item"]["defindex"], field="Strange Part")
            for part in strange_parts
            if part.get("killEater")
        ]
        draft.spells = list(
            resolve_spell_names([spell["name"] for spell in raw.get("spells", [])], self.schema)
        )
        if recipe.get("inputItems"):
            draft.recipe_inputs = list(parse_recipe_inputs(recipe["inputItems"], self.schema))
        minimum_tier = (
            3 if draft.killstreaker_id is not None else 2 if draft.sheen_id is not None else 0
        )
        if "killstreakTier" in raw and draft.killstreak_tier < minimum_tier:
            raise ParseError("Conflicting killstreak tier and attributes")
        draft.killstreak_tier = max(minimum_tier, draft.killstreak_tier)
        return draft

    def parse(self, extracted: ItemDraft, context: None = None) -> Item:
        return extracted.to_item()
