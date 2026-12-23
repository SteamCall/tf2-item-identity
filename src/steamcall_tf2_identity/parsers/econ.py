from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from typing import NamedTuple, TypedDict
from urllib.parse import parse_qs, urlsplit

from steamcall_tf2_identity.codecs.sku import SKU, SKUProjection
from steamcall_tf2_identity.enums import KILLSTREAK_TIER_NAMES, WEAR_IDS_BY_NAME, KillstreakTier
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
_RECIPE_OUTPUT_HEADER = (
    "You will receive all of the following outputs once all of the inputs are fulfilled."
)


class _MarketSKU(NamedTuple):
    defindex: int
    tier: KillstreakTier
    target: int | None = None
    output: int | None = None
    output_quality: int | None = None
    output_line: str | None = None
    applies_to: str | None = None
    series: int | None = None


# SKU conventions verified against the public Valve pool and offline SKU parsers.
_KILLSTREAK_SKU_TARGETS = {
    "Bat": 190,
    "Bonesaw": 198,
    "Bottle": 191,
    "Fire Axe": 192,
    "Fists": 195,
    "Flame Thrower": 208,
    "Flying Guillotine": 812,
    "Gloves of Running Urgently": 239,
    "Grenade Launcher": 206,
    "Huo-Long Heater": 811,
    "Knife": 194,
    "Kukri": 193,
    "Lugermorph": 160,
    "Medi Gun": 211,
    "Minigun": 202,
    "Neon Annihilator": 813,
    "Pistol": 209,
    "Revolver": 210,
    "Rocket Launcher": 205,
    "Scattergun": 200,
    "Shotgun": 199,
    "Shovel": 196,
    "SMG": 203,
    "Sniper Rifle": 201,
    "Stickybomb Launcher": 207,
    "Syringe Gun": 204,
    "Wrench": 197,
}
_FABRICATOR_SKUS = {
    f"{KILLSTREAK_TIER_NAMES[tier]} {weapon} Kit Fabricator": _MarketSKU(
        defindex, tier, target, output, 6, f"{KILLSTREAK_TIER_NAMES[tier]} {weapon} Kit"
    )
    for defindex, tier, output in (
        (20002, KillstreakTier.SPECIALIZED, 6523),
        (20003, KillstreakTier.PROFESSIONAL, 6526),
    )
    for weapon, target in _KILLSTREAK_SKU_TARGETS.items()
}
_KIT_SKUS = {
    f"{KILLSTREAK_TIER_NAMES[tier]} {weapon} Kit": _MarketSKU(
        defindex, tier, target, applies_to=weapon
    )
    for defindex, tier in (
        (6527, KillstreakTier.BASIC),
        (6523, KillstreakTier.SPECIALIZED),
        (6526, KillstreakTier.PROFESSIONAL),
    )
    for weapon, target in _KILLSTREAK_SKU_TARGETS.items()
}
_COLLECTOR_SKUS = {
    f"Collector's {weapon} Chemistry Set": _MarketSKU(
        20006,
        KillstreakTier.NONE,
        output=output,
        output_quality=14,
        output_line=f"Collector's {weapon}",
    )
    for weapon, output in {
        "Red-Tape Recorder": 810,
        "Flying Guillotine": 812,
        "Neon Annihilator": 813,
        "Gloves of Running Urgently": 239,
        "Huo-Long Heater": 811,
    }.items()
}
_KILLSTREAK_KIT_TARGET_RE = re.compile(
    r"This Killstreak Kit can be applied to (?:a |an |the )?(.+)\."
)
_STRANGIFIER_SERIES = {20000: 1, 20001: None, 20005: 2}
_TARGET_RE = re.compile(r"^Tool Target: (?P<name>.+)$")
_CRATE_RE = re.compile(r"(?:Crate )?Series #(?P<series>[0-9]+)")
_UNCRAFTABLE_RE = re.compile(
    r"(?:Not Usable in Crafting|\(\s*Not Usable in Crafting\s*\))", re.IGNORECASE
)
_NOT_TRADE_OR_CRAFT = "Not Tradable, Marketable, or Usable in Crafting"
_NOT_TRADE_OR_CRAFT_RE = re.compile(
    rf"(?:{_NOT_TRADE_OR_CRAFT}|\(\s*{_NOT_TRADE_OR_CRAFT}\s*\))", re.IGNORECASE
)
_RESTRICTED_ITEM_LINES = frozenset(
    (
        "( Loaner - Cannot be traded, marketed, crafted, or modified )",
        "( Not Tradable, Marketable, Usable in Crafting, or Gift Wrappable )",
    )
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


class EconAction(TypedDict, total=False):
    name: str
    link: str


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
    actions: list[EconAction]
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

    @staticmethod
    def _wiki_definition(raw: EconItem) -> int | None:
        definition = None
        for action in raw.get("actions", []):
            link = action.get("link")
            if action.get("name") != "Item Wiki Page..." or not isinstance(link, str):
                continue
            url = urlsplit(link)
            if (
                url.scheme not in ("http", "https")
                or url.netloc.lower() != "wiki.teamfortress.com"
                or url.path != "/scripts/itemredirect.php"
                or url.fragment
            ):
                continue
            ids = parse_qs(url.query, keep_blank_values=True, max_num_fields=8).get("id", [])
            if len(ids) != 1:
                raise ParseError("Expected one Wiki action definition")
            definition = _consistent(
                definition, parse_amount(ids[0], field="Wiki action definition"), "defindex"
            )
        return definition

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
        return self._extract(raw)

    def project_fabricator_sku(self, raw: EconItem) -> SKUProjection:
        """Project a reviewed Killstreak Fabricator's Econ description to a market SKU."""
        return self._project_market_sku(raw, fabricator_only=True)

    def project_market_sku(self, raw: EconItem) -> SKUProjection:
        """Project a reviewed Kit, Fabricator or Chemistry Set to a market SKU."""
        return self._project_market_sku(raw, fabricator_only=False)

    def _project_market_sku(self, raw: EconItem, *, fabricator_only: bool) -> SKUProjection:
        omitted: list[str] = []
        try:
            name = raw.get("market_hash_name", "")
            market = _FABRICATOR_SKUS.get(name)
            if market is None and not fabricator_only:
                market = (
                    _KIT_SKUS.get(name)
                    or _COLLECTOR_SKUS.get(name)
                    or self._strangifier_market_sku(raw, name)
                )
            if market is None and fabricator_only:
                raise SchemaLookupError("No market SKU target for this Fabricator name")
            if market is None:
                raise SchemaLookupError("No reviewed market SKU for this item")
            chemistry = market.tier == KillstreakTier.NONE
            observed = self._extract(
                raw, market_sku=market, omitted=omitted if chemistry else None
            ).to_item()
        except ParseError:
            raise
        except (KeyError, TypeError, ValueError, OverflowError, AttributeError):
            raise ParseError("Invalid market SKU input") from None
        core = observed.core
        if core.target_defindex is not None and core.target_defindex != market.target:
            raise ParseError("Conflicting market SKU target evidence")
        projected = Item(
            ItemCore(
                defindex=core.defindex,
                quality=core.quality,
                craftable=core.craftable,
                tradable=core.tradable,
                killstreak_tier=core.killstreak_tier,
                target_defindex=market.target,
                output_defindex=core.output_defindex,
                output_quality=core.output_quality,
            )
        )
        inferred: tuple[str, ...] = ("target_defindex",) if market.target is not None else ()
        if chemistry:
            inferred += ("output_defindex",)
        projected_fields = projected.to_flat_dict(include_meta=False)
        return SKUProjection(
            SKU.to_string(projected),
            tuple(
                field
                for field, value in observed.to_flat_dict(include_meta=False).items()
                if field in omitted or (field not in inferred and value != projected_fields[field])
            ),
            inferred,
        )

    @staticmethod
    def _source_definition(raw: EconItem, wiki_definition: int | None) -> int | None:
        definition = wiki_definition
        if "defindex" in raw:
            definition = _consistent(
                definition, parse_amount(raw["defindex"], field="defindex"), "defindex"
            )
        return definition

    def _strangifier_market_sku(self, raw: EconItem, name: str) -> _MarketSKU | None:
        stem = name.split(" Series #", 1)[0]
        suffix = " Strangifier Chemistry Set"
        if not stem.endswith(suffix):
            return None
        definition = self._source_definition(raw, self._wiki_definition(raw))
        if definition is None or definition not in _STRANGIFIER_SERIES:
            return None
        series = _STRANGIFIER_SERIES[definition]
        if name != (f"{stem} Series #{series}" if series is not None else stem):
            return None
        label = stem.removesuffix(suffix)
        target = self.schema.get_defindex_by_name(label)
        lookup = getattr(self.schema, "get_recipe_output_definition", None)
        if target is None or lookup is None or lookup(definition, target) != 6522:
            return None
        return _MarketSKU(
            definition, KillstreakTier.NONE, target, 6522, 6, f"{label} Strangifier", series=series
        )

    def _extract(
        self,
        raw: EconItem,
        *,
        market_sku: _MarketSKU | None = None,
        omitted: list[str] | None = None,
    ) -> ItemDraft:
        if raw.get("appid", 440) != 440:
            raise ValueError("Expected TF2 item")
        categories = self._category_map(raw)
        wiki_definition = self._wiki_definition(raw)
        definition = self._source_definition(raw, wiki_definition)
        market_hash_name = raw.get("market_hash_name") or raw.get("name") or ""
        draft = ItemDraft(
            asset_id=raw.get("assetid"),
            tradable=parse_flag(raw.get("tradable", True)),
            quantity=parse_amount(raw.get("amount", 1)),
            source="econ",
        )
        if market_sku is not None:
            if definition != market_sku.defindex:
                if market_sku.defindex in (20002, 20003):
                    tier_name = KILLSTREAK_TIER_NAMES[market_sku.tier].removesuffix(" Killstreak")
                    raise ParseError(f"Expected the {tier_name} Fabricator definition")
                raise ParseError("Unexpected definition for market SKU")
            draft.quality = 6
            draft.output_quality = market_sku.output_quality
            draft.killstreak_tier = market_sku.tier
            draft.output_defindex = market_sku.output
        elif market_hash_name:
            try:
                parsed_market = self.market_hash_parser.parse_result(
                    market_hash_name,
                    allow_market_alias=definition is None and bool(raw.get("market_hash_name")),
                    definition_hint=definition,
                )
            except SchemaLookupError:
                if definition is None or wiki_definition is not None:
                    raise
                parsed_market = None
            except ParseError:
                parsed_market = None
            if parsed_market is not None:
                self._apply_market_hash(draft, parsed_market.item.core)
                draft.market_definition_alias = parsed_market.item.meta.market_definition_alias
        if definition is not None:
            draft.defindex = definition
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
        output_line = None
        kit_target_confirmed = False
        descriptions = raw.get("descriptions", [])
        for desc in _without_case_effects(descriptions):
            if desc.get("type") == "usertext":
                continue
            value = desc.get("value", "")
            stripped = value.strip()
            if stripped == "Festivized":
                draft.festivized = True
                continue
            if _UNCRAFTABLE_RE.fullmatch(stripped):
                draft.craftable = False
                continue
            if stripped in _RESTRICTED_ITEM_LINES or _NOT_TRADE_OR_CRAFT_RE.fullmatch(stripped):
                if "tradable" in raw and draft.tradable:
                    raise ParseError("Conflicting tradability evidence")
                draft.tradable = draft.craftable = False
                continue
            if stripped == "The following are the inputs that must be fulfilled.":
                section = "inputs"
                continue
            if stripped == _RECIPE_OUTPUT_HEADER:
                section = "outputs"
                continue
            if section == "outputs" and output_line is None and stripped:
                output_line = stripped.removeprefix("Output: ")
            if (
                market_sku is not None
                and market_sku.applies_to is not None
                and (applies := _KILLSTREAK_KIT_TARGET_RE.fullmatch(stripped)) is not None
            ):
                if applies[1] != market_sku.applies_to:
                    raise ParseError("Conflicting Killstreak Kit target description")
                kit_target_confirmed = True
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
            elif draft.crate_series is None and (match := _CRATE_RE.fullmatch(stripped)):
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
            if omitted is None:
                draft.recipe_inputs = list(parse_recipe_inputs(recipe_inputs, self.schema))
            else:
                omitted.append("recipe_inputs")
        if market_sku is not None:
            if (
                draft.quality != 6
                or draft.killstreak_tier != market_sku.tier
                or draft.output_defindex != market_sku.output
                or (market_sku.output_line is not None and output_line != market_sku.output_line)
            ):
                if market_sku.defindex in (20002, 20003):
                    raise ParseError("Conflicting Fabricator recipe evidence")
                raise ParseError("Conflicting market SKU evidence")
            if market_sku.applies_to is not None and not kit_target_confirmed:
                raise ParseError("Missing official Killstreak Kit target description")
            if market_sku.series is not None:
                draft.crate_series = _consistent(
                    draft.crate_series, market_sku.series, "recipe series"
                )
        if (
            definition is not None
            and draft.target_defindex is not None
            and draft.output_defindex is not None
        ):
            lookup = getattr(self.schema, "get_recipe_output_definition", None)
            if (
                lookup is not None
                and lookup(definition, draft.target_defindex) == draft.output_defindex
            ):
                target_item = self.schema.get_schema_item_by_defindex(draft.target_defindex)
                output_item = self.schema.get_schema_item_by_defindex(draft.output_defindex)
                if target_item is None or output_item is None or output_line is None:
                    raise SchemaLookupError("Missing observed recipe output")
                expected = f"{target_item.item_name} {output_item.item_name}"
                if MarketHashNameParser._fold_hinted_name(
                    output_line
                ) != MarketHashNameParser._fold_hinted_name(expected):
                    raise ParseError("Conflicting recipe output evidence")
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
