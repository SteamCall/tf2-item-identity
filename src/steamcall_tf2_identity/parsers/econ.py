from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from typing import TypedDict

from steamcall_tf2_identity.enums import WEAR_IDS_BY_NAME
from steamcall_tf2_identity.errors import ParseError, SchemaLookupError
from steamcall_tf2_identity.model.draft import ItemDraft
from steamcall_tf2_identity.model.item import Item, ItemCore
from steamcall_tf2_identity.parsers.base import BaseParser
from steamcall_tf2_identity.parsers.helpers import parse_recipe_inputs, resolve_spell_names
from steamcall_tf2_identity.parsers.market_hash_name import MarketHashNameParser
from steamcall_tf2_identity.providers.base import SchemaProvider

from .helpers import get_static_crate_series, parse_amount, parse_flag, require_schema_id

_EFFECT_RE = re.compile(r"^★ Unusual Effect: (?P<name>.+)$")
_SHEEN_RE = re.compile(r"^Killstreaker: (?P<killstreaker>.+)$")
_KS_SHEEN_RE = re.compile(r"^Sheen: (?P<sheen>.+)$")
_FABRICATOR_META_RE = re.compile(r"^\(Killstreaker: (?P<killstreaker>.+), Sheen: (?P<sheen>.+)\)$")
_FABRICATOR_SHEEN_RE = re.compile(r"^\(Sheen: (?P<sheen>.+)\)$")
_PAINT_RE = re.compile(r"^Paint Color: (?P<name>.+)$")
_PART_RE = re.compile(r"^Strange Part: (?P<name>.+)$")
_STRANGE_COUNTER_RE = re.compile(r"(?P<label>[^():\r\n]+):\s*(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)")
_SPELL_RE = re.compile(r"^Halloween: (?P<name>.+?)(?: \(.+\))?$")
_USES_RE = re.compile(r"^(?:This is a limited use item\. )?Uses: (?P<count>[0-9]+)$")
_CRAFT_RE = re.compile(r"^Input: (?P<qty>[0-9]+) x (?P<name>.+)$")
_GENERIC_INPUT_RE = re.compile(r"^(?P<name>.+?) x (?P<qty>[0-9]+)$")
_OUTPUT_RE = re.compile(r"^Output: (?P<name>.+)$")
_TARGET_RE = re.compile(r"^Tool Target: (?P<name>.+)$")
_CRATE_RE = re.compile(r"\bSeries #(?P<series>[0-9]+)\b")
_UNCRAFTABLE_RE = re.compile(
    r"(?:Not Usable in Crafting|\(\s*Not Usable in Crafting\s*\))", re.IGNORECASE
)
_NOT_TRADE_OR_CRAFT = "Not Tradable, Marketable, or Usable in Crafting"
_NOT_TRADE_OR_CRAFT_RE = re.compile(
    rf"(?:{_NOT_TRADE_OR_CRAFT}|\(\s*{_NOT_TRADE_OR_CRAFT}\s*\))", re.IGNORECASE
)


def _consistent(previous: int | None, observed: int, field: str) -> int:
    if previous is not None and previous != observed:
        raise ParseError(f"Conflicting {field} evidence")
    return observed


class EconTag(TypedDict, total=False):
    category: str
    name: str
    localized_tag_name: str
    internal_name: str


class EconDescription(TypedDict, total=False):
    value: str
    color: str
    type: str
    name: str


def _without_case_effects(descriptions: Iterable[EconDescription]) -> Iterator[EconDescription]:
    in_case_effect_section = False
    for desc in descriptions:
        value = desc.get("value", "")
        if isinstance(value, str) and desc.get("type") != "usertext":
            if value == "Case Global Unusual Effect(s)":
                in_case_effect_section = True
                continue
            if in_case_effect_section and value.startswith("★ Unusual Effect: "):
                continue
        yield desc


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
                if (
                    category in ("Quality", "Exterior")
                    and category in categories
                    and categories[category] != name
                ):
                    raise ParseError("Conflicting Econ tags")
                categories[str(category)] = str(name)
        return categories

    def _part_from_counter(self, item: ItemDraft, line: str) -> int | None:
        if item.defindex < 0 or item.market_definition_alias:
            return None
        if line.startswith("(") and line.endswith(")"):
            line = line[1:-1]
        elif item.paintkit_id is None:
            return None
        match = _STRANGE_COUNTER_RE.fullmatch(line)
        if match is None:
            return None
        label = match["label"].strip()
        part = self.schema.get_strange_part_by_score_type(label)
        if part is None:
            return None
        entry = self.schema.get_schema_item_by_defindex(item.defindex)
        if entry is None or entry.builtin_strange_scores is None:
            return None
        normalized = " ".join(label.lower().split())
        if any(
            normalized == " ".join(score.lower().split())
            or part == self.schema.get_strange_part_by_score_type(score)
            for score in entry.builtin_strange_scores
        ):
            return None
        return part

    @staticmethod
    def _apply_market_hash(draft: ItemDraft, core: ItemCore) -> None:
        # Called before applying any structured evidence.
        draft.defindex = core.defindex
        draft.quality = core.quality
        draft.craftable = core.craftable
        draft.australium = core.australium
        draft.festivized = core.festivized
        draft.killstreak_tier = core.killstreak_tier
        draft.effect_id = core.effect_id
        draft.paintkit_id = core.paintkit_id
        draft.wear = core.wear
        draft.target_defindex = core.target_defindex
        draft.output_defindex = core.output_defindex
        draft.output_quality = core.output_quality
        draft.elevated_quality = core.elevated_quality
        draft.crate_series = core.crate_series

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
                parsed_market = self.market_hash_parser.parse_result(
                    market_hash_name, allow_market_alias=bool(raw.get("market_hash_name"))
                )
            except SchemaLookupError:
                if "defindex" not in raw:
                    raise
                parsed_market = None
            except ParseError:
                parsed_market = None
            if parsed_market is not None:
                self._apply_market_hash(draft, parsed_market.item.core)
                draft.market_definition_alias = parsed_market.item.meta.market_definition_alias
        if "defindex" in raw:
            draft.defindex = parse_amount(raw["defindex"], field="defindex")
            draft.market_definition_alias = False
        quality_name = categories.get("Quality")
        if quality_name is not None:
            draft.quality = require_schema_id(
                self.schema.get_quality_by_name(quality_name), "quality"
            )
        wear_name = categories.get("Exterior")
        if wear_name is not None:
            draft.wear = _consistent(
                draft.wear,
                require_schema_id(WEAR_IDS_BY_NAME.get(wear_name.lower()), "wear"),
                "wear",
            )
        section: str | None = None
        recipe_inputs = []
        descriptions = raw.get("descriptions", [])
        for desc in _without_case_effects(descriptions):
            if desc.get("type") == "usertext":
                continue
            value = desc.get("value", "")
            stripped = value.strip()
            if _UNCRAFTABLE_RE.fullmatch(stripped):
                draft.craftable = False
                continue
            if _NOT_TRADE_OR_CRAFT_RE.fullmatch(stripped):
                if "tradable" in raw and draft.tradable:
                    raise ParseError("Conflicting tradability evidence")
                draft.tradable = draft.craftable = False
                continue
            if stripped == "The following are the inputs that must be fulfilled.":
                section = "inputs"
                continue
            if stripped == (
                "You will receive all of the following outputs once all of the "
                "inputs are fulfilled."
            ):
                section = "outputs"
                continue
            # Steam descriptions can contain player-supplied custom text. Only canonical
            # description forms are interpreted by this parser.
            if match := _EFFECT_RE.fullmatch(value):
                effect = require_schema_id(
                    self.schema.get_effect_by_name(match.group("name")), "effect"
                )
                draft.effect_id = _consistent(draft.effect_id, effect, "effect")
            elif match := _SHEEN_RE.match(value):
                killstreaker = require_schema_id(
                    self.schema.get_killstreaker_by_name(match.group("killstreaker")),
                    "killstreaker",
                )
                draft.killstreaker_id = _consistent(
                    draft.killstreaker_id, killstreaker, "killstreaker"
                )
                draft.killstreak_tier = max(draft.killstreak_tier, 3)
            elif match := _KS_SHEEN_RE.match(value):
                sheen = require_schema_id(
                    self.schema.get_sheen_by_name(match.group("sheen")), "sheen"
                )
                draft.sheen_id = _consistent(draft.sheen_id, sheen, "sheen")
                draft.killstreak_tier = max(draft.killstreak_tier, 2)
            elif match := _FABRICATOR_META_RE.match(value):
                killstreaker = require_schema_id(
                    self.schema.get_killstreaker_by_name(match.group("killstreaker")),
                    "killstreaker",
                )
                sheen = require_schema_id(
                    self.schema.get_sheen_by_name(match.group("sheen")), "sheen"
                )
                draft.killstreaker_id = _consistent(
                    draft.killstreaker_id, killstreaker, "killstreaker"
                )
                draft.sheen_id = _consistent(draft.sheen_id, sheen, "sheen")
                draft.killstreak_tier = max(draft.killstreak_tier, 3)
            elif match := _FABRICATOR_SHEEN_RE.match(value):
                sheen = require_schema_id(
                    self.schema.get_sheen_by_name(match.group("sheen")), "sheen"
                )
                draft.sheen_id = _consistent(draft.sheen_id, sheen, "sheen")
                draft.killstreak_tier = max(draft.killstreak_tier, 2)
            elif match := _PAINT_RE.match(value):
                paint = require_schema_id(
                    self.schema.get_paint_by_name(match.group("name")), "paint"
                )
                draft.paint_id = _consistent(draft.paint_id, paint, "paint")
            elif match := _PART_RE.match(value):
                part = self.schema.get_strange_part_by_score_type(match.group("name"))
                draft.strange_parts.append(require_schema_id(part, "Strange Part"))
            elif match := _SPELL_RE.match(value):
                draft.spells.extend(resolve_spell_names([match.group("name")], self.schema))
            elif match := _USES_RE.fullmatch(stripped):
                count = parse_amount(match.group("count"), field="uses")
                draft.uses_remaining = _consistent(draft.uses_remaining, count, "uses")
            elif draft.crate_series is None and (match := _CRATE_RE.search(value)):
                draft.crate_series = parse_amount(match.group("series"), field="crate series")
            elif match := _TARGET_RE.match(value):
                target = require_schema_id(
                    self.schema.get_defindex_by_name(match.group("name")), "tool target"
                )
                draft.target_defindex = _consistent(draft.target_defindex, target, "tool target")
            elif match := _OUTPUT_RE.match(value):
                output = require_schema_id(
                    self.schema.get_defindex_by_name(match.group("name")), "recipe output"
                )
                draft.output_defindex = _consistent(draft.output_defindex, output, "recipe output")
            elif section == "inputs" and (match := _GENERIC_INPUT_RE.match(stripped)):
                recipe_inputs.append({"quantity": match.group("qty"), "name": match.group("name")})
            elif (
                section is None
                and desc.get("name") == "attribute"
                and (desc.get("color") or "").lower() == "756b5e"
                and desc.get("type") in (None, "text")
            ):
                part = self._part_from_counter(draft, stripped)
                if part is not None:
                    draft.strange_parts.append(part)
        for desc in descriptions:
            if desc.get("type") != "usertext" and (match := _CRAFT_RE.match(desc.get("value", ""))):
                recipe_inputs.append({"quantity": match.group("qty"), "name": match.group("name")})
        if recipe_inputs:
            draft.recipe_inputs = list(parse_recipe_inputs(recipe_inputs, self.schema))
        if draft.output_defindex is not None and draft.output_quality is None:
            output_item = self.schema.get_schema_item_by_defindex(draft.output_defindex)
            if output_item is not None:
                draft.output_quality = output_item.item_quality
        if draft.crate_series is None and draft.defindex >= 0 and not draft.market_definition_alias:
            draft.crate_series = get_static_crate_series(
                self.schema.get_items_game_item_by_defindex(draft.defindex)
            )
        if draft.quality == -1:
            draft.quality = 6
        return draft

    def parse(self, extracted: ItemDraft, context: None = None) -> Item:
        return extracted.to_item()
