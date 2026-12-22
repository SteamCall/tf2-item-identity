from __future__ import annotations

import re
from typing import TypedDict

from steamcall_tf2_identity.enums import WEAR_IDS_BY_NAME
from steamcall_tf2_identity.errors import ParseError
from steamcall_tf2_identity.model.draft import ItemDraft
from steamcall_tf2_identity.model.item import Item
from steamcall_tf2_identity.parsers.base import BaseParser
from steamcall_tf2_identity.parsers.helpers import parse_recipe_inputs, resolve_spell_names
from steamcall_tf2_identity.parsers.market_hash_name import MarketHashNameParser
from steamcall_tf2_identity.providers.base import SchemaProvider

from .helpers import parse_amount, parse_flag

_EFFECT_RE = re.compile(r"^★ Unusual Effect: (?P<name>.+)$")
_SHEEN_RE = re.compile(r"^Killstreaker: (?P<killstreaker>.+)$")
_KS_SHEEN_RE = re.compile(r"^Sheen: (?P<sheen>.+)$")
_FABRICATOR_META_RE = re.compile(r"^\(Killstreaker: (?P<killstreaker>.+), Sheen: (?P<sheen>.+)\)$")
_FABRICATOR_SHEEN_RE = re.compile(r"^\(Sheen: (?P<sheen>.+)\)$")
_PAINT_RE = re.compile(r"^Paint Color: (?P<name>.+)$")
_PART_RE = re.compile(r"^Strange Part: (?P<name>.+)$")
_SPELL_RE = re.compile(r"^Halloween: (?P<name>.+?)(?: \(.+\))?$")
_USES_RE = re.compile(r"Uses: (?P<count>\d+)")
_CRAFT_RE = re.compile(r"^Input: (?P<qty>\d+) x (?P<name>.+)$")
_GENERIC_INPUT_RE = re.compile(r"^(?P<name>.+?) x (?P<qty>\d+)$")
_OUTPUT_RE = re.compile(r"^Output: (?P<name>.+)$")
_TARGET_RE = re.compile(r"^Tool Target: (?P<name>.+)$")
_CRATE_RE = re.compile(r"Series #(?P<series>\d+)")


class EconTag(TypedDict, total=False):
    category: str
    name: str
    localized_tag_name: str
    internal_name: str


class EconDescription(TypedDict, total=False):
    value: str
    color: str
    type: str


class EconItem(TypedDict, total=False):
    contextid: str | None
    classid: str | None
    instanceid: str | None
    marketable: bool
    icon_url: str | None
    icon_url_large: str | None
    name_color: str | None
    background_color: str | None
    appid: int
    assetid: str
    tradable: bool
    market_hash_name: str
    name: str
    type: str
    tags: list[EconTag]
    descriptions: list[EconDescription]
    fraudwarnings: list[str]
    defindex: int
    amount: str | int


class EconParser(BaseParser[EconItem, ItemDraft, None]):
    def __init__(self, schema: SchemaProvider):
        super().__init__(schema)
        self.market_hash_parser = MarketHashNameParser(schema)

    def _category_map(self, raw: EconItem) -> dict[str, str]:
        categories: dict[str, str] = {}
        for tag in raw.get("tags", []):
            category = tag.get("category")
            name = tag.get("name") or tag.get("localized_tag_name") or tag.get("internal_name")
            if category and name:
                categories[str(category)] = str(name)
        return categories

    def _merge_market_hash_item(self, draft: ItemDraft, market_item: ItemDraft) -> None:
        if draft.defindex == -1 and market_item.defindex != -1:
            draft.defindex = market_item.defindex
        if draft.quality == -1 and market_item.quality != -1:
            draft.quality = market_item.quality
        if not draft.australium and market_item.australium:
            draft.australium = True
        if not draft.festivized and market_item.festivized:
            draft.festivized = True
        if draft.killstreak_tier == 0 and market_item.killstreak_tier:
            draft.killstreak_tier = market_item.killstreak_tier
        if draft.effect_id is None and market_item.effect_id is not None:
            draft.effect_id = market_item.effect_id
        if draft.paintkit_id is None and market_item.paintkit_id is not None:
            draft.paintkit_id = market_item.paintkit_id
        if draft.wear is None and market_item.wear is not None:
            draft.wear = market_item.wear
        if draft.target_defindex is None and market_item.target_defindex is not None:
            draft.target_defindex = market_item.target_defindex
        if draft.output_defindex is None and market_item.output_defindex is not None:
            draft.output_defindex = market_item.output_defindex
        if draft.output_quality is None and market_item.output_quality is not None:
            draft.output_quality = market_item.output_quality
        if draft.elevated_quality is None and market_item.elevated_quality is not None:
            draft.elevated_quality = market_item.elevated_quality
        if draft.crate_series is None and market_item.crate_series is not None:
            draft.crate_series = market_item.crate_series

    def extract(self, raw: EconItem) -> ItemDraft:
        if raw.get("appid", 440) != 440:
            raise ValueError("Expected TF2 item")
        categories = self._category_map(raw)
        market_hash_name = raw.get("market_hash_name") or raw.get("name") or ""
        draft = ItemDraft(
            asset_id=raw.get("assetid"),
            tradable=parse_flag(raw.get("tradable", True)),
            quantity=parse_amount(raw.get("amount", 1)),
            source="econ",
        )
        if market_hash_name:
            try:
                parsed_market = self.market_hash_parser.parse_item(market_hash_name)
            except ParseError:
                parsed_market = None
            if parsed_market is not None:
                self._merge_market_hash_item(draft, ItemDraft.from_item(parsed_market))
        if "defindex" in raw:
            draft.defindex = int(raw["defindex"])
        quality_name = categories.get("Quality")
        if quality_name is not None:
            draft.quality = self.schema.get_quality_by_name(quality_name) or draft.quality
        wear_name = categories.get("Exterior")
        if wear_name is not None:
            draft.wear = WEAR_IDS_BY_NAME.get(wear_name.lower())
        section: str | None = None
        recipe_inputs = []
        for desc in raw.get("descriptions", []):
            value = desc.get("value", "")
            stripped = value.strip()
            if stripped == "The following are the inputs that must be fulfilled.":
                section = "inputs"
                continue
            if stripped == (
                "You will receive all of the following outputs once all of the "
                "inputs are fulfilled."
            ):
                section = "outputs"
                continue
            if match := _EFFECT_RE.match(value):
                draft.effect_id = self.schema.get_effect_by_name(match.group("name"))
            elif match := _SHEEN_RE.match(value):
                draft.killstreaker_id = self.schema.get_killstreaker_by_name(
                    match.group("killstreaker")
                )
                draft.killstreak_tier = max(draft.killstreak_tier, 3)
            elif match := _KS_SHEEN_RE.match(value):
                draft.sheen_id = self.schema.get_sheen_by_name(match.group("sheen"))
                draft.killstreak_tier = max(draft.killstreak_tier, 2)
            elif match := _FABRICATOR_META_RE.match(value):
                draft.killstreaker_id = self.schema.get_killstreaker_by_name(
                    match.group("killstreaker")
                )
                draft.sheen_id = self.schema.get_sheen_by_name(match.group("sheen"))
                draft.killstreak_tier = max(draft.killstreak_tier, 3)
            elif match := _FABRICATOR_SHEEN_RE.match(value):
                draft.sheen_id = self.schema.get_sheen_by_name(match.group("sheen"))
                draft.killstreak_tier = max(draft.killstreak_tier, 2)
            elif match := _PAINT_RE.match(value):
                draft.paint_id = self.schema.get_paint_by_name(match.group("name"))
            elif match := _PART_RE.match(value):
                part = self.schema.get_strange_part_by_score_type(match.group("name"))
                if part is not None:
                    draft.strange_parts.append(part)
            elif match := _SPELL_RE.match(value):
                draft.spells.extend(resolve_spell_names([match.group("name")], self.schema))
            elif match := _USES_RE.search(value):
                draft.uses_remaining = int(match.group("count"))
            elif draft.crate_series is None and (match := _CRATE_RE.search(value)):
                draft.crate_series = int(match.group("series"))
            elif match := _TARGET_RE.match(value):
                draft.target_defindex = self.schema.get_defindex_by_name(match.group("name"))
            elif match := _OUTPUT_RE.match(value):
                draft.output_defindex = self.schema.get_defindex_by_name(match.group("name"))
            elif section == "inputs" and (match := _GENERIC_INPUT_RE.match(stripped)):
                recipe_inputs.append(
                    {"quantity": int(match.group("qty")), "name": match.group("name")}
                )
        for desc in raw.get("descriptions", []):
            if match := _CRAFT_RE.match(desc.get("value", "")):
                recipe_inputs.append(
                    {"quantity": int(match.group("qty")), "name": match.group("name")}
                )
        if recipe_inputs:
            draft.recipe_inputs = list(parse_recipe_inputs(recipe_inputs, self.schema))
        if draft.output_defindex is not None and draft.output_quality is None:
            output_item = self.schema.get_schema_item_by_defindex(draft.output_defindex)
            if output_item is not None:
                draft.output_quality = output_item.item_quality
        if draft.quality == -1:
            draft.quality = 6
        return draft

    def parse(self, extracted: ItemDraft, context: None = None) -> Item:
        return extracted.to_item()
