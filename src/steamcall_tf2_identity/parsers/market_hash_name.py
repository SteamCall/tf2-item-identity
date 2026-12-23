from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, replace

from steamcall_tf2_identity._validation import parse_amount
from steamcall_tf2_identity.enums import KILLSTREAK_TIER_NAMES, WEAR_IDS_BY_NAME
from steamcall_tf2_identity.errors import ParseError, SchemaLookupError
from steamcall_tf2_identity.model.draft import ItemDraft
from steamcall_tf2_identity.model.item import Item
from steamcall_tf2_identity.parsers.base import BaseParser
from steamcall_tf2_identity.providers.base import SchemaProvider

_NUMBER_RE = re.compile(r"^(?P<name>.+?)\s+#(?P<number>[0-9]{1,10})$")
_WEAR_RE = re.compile(r"^(?P<name>.+?)\s+\((?P<wear>[^()]+)\)$")

_KILLSTREAK_OUTPUT_BY_TIER = {
    1: 6527,
    2: 6523,
    3: 6526,
}

_KIT_FABRICATOR_DEFINDEX_BY_TIER = {
    1: 20001,
    2: 20002,
    3: 20003,
}

_UNKNOWN_TRAITS = (
    "craftable",
    "tradable",
    "paint_id",
    "spells",
    "strange_parts",
    "sheen_id",
    "killstreaker_id",
    "recipe_inputs",
    "craft_number",
    "uses_remaining",
    "uses_total",
    "quantity",
    "level",
    "asset_id",
    "original_id",
    "custom_name",
    "custom_description",
)


@dataclass(frozen=True, slots=True)
class MarketHashNameParseResult:
    item: Item
    lossy: bool
    unknown_traits: tuple[str, ...]
    normalized_name: str


class MarketHashNameParser(BaseParser[str, str, None]):
    def extract(self, raw: str) -> str:
        if not isinstance(raw, str) or len(raw) > 1024:
            raise ParseError("market_hash_name input must be a string")
        normalized = " ".join(raw.split())
        if normalized.count(" ") >= 64:
            raise ParseError("market_hash_name has too many components")
        if not normalized:
            raise ParseError("market_hash_name input is empty")
        return normalized

    def parse(self, extracted: str, context: None = None) -> Item:
        return self.parse_result(extracted).item

    def parse_result(
        self, raw: str, *, allow_market_alias: bool = True, definition_hint: int | None = None
    ) -> MarketHashNameParseResult:
        normalized = self.extract(raw)
        draft = ItemDraft(source="market_hash_name")
        try:
            parsed = self._parse_with_state(normalized, draft, [512], definition_hint)
        except SchemaLookupError:
            parsed = self._market_alias(normalized, draft) if allow_market_alias else None
            if parsed is None:
                raise
        if parsed is None and allow_market_alias:
            parsed = self._market_alias(normalized, draft)
        if parsed is None:
            raise ParseError("Unable to resolve market_hash_name")
        self._finalize(parsed)
        try:
            item = parsed.to_item()
        except ValueError:
            raise ParseError("Invalid identity attributes in market_hash_name") from None
        return MarketHashNameParseResult(
            item=item,
            lossy=True,
            unknown_traits=(*_UNKNOWN_TRAITS, "defindex")
            if parsed.market_definition_alias
            else _UNKNOWN_TRAITS,
            normalized_name=normalized,
        )

    def _market_alias(self, name: str, draft: ItemDraft) -> ItemDraft | None:
        lookup = getattr(self.schema, "get_market_defindex_by_name", None)
        if lookup is not None and (definition := lookup(name)) is not None:
            return replace(draft, defindex=definition, market_definition_alias=True)
        return None

    @staticmethod
    def _name_splits(name: str) -> list[tuple[str, str]]:
        return [(name[:index], name[index + 1 :]) for index, ch in enumerate(name) if ch == " "]

    def _parse_with_state(
        self, name: str, draft: ItemDraft, budget: list[int], definition_hint: int | None = None
    ) -> ItemDraft | None:
        if budget[0] == 0:
            raise ParseError("Name has too many candidate interpretations")
        budget[0] -= 1
        working, draft = self._strip_suffixes(name, draft)

        tool = self._try_parse_tool(working, draft, budget, definition_hint)
        if tool is not None:
            return tool

        direct = self._resolve_direct_name(working, draft, definition_hint)
        if direct is not None:
            return direct

        if definition_hint is not None and draft.wear is not None:
            hinted = self._resolve_hinted_decorated_name(working, draft, definition_hint)
            if hinted is not None:
                return hinted

        for next_name, next_draft in self._prefix_branches(working, draft):
            resolved = self._parse_with_state(next_name, next_draft, budget, definition_hint)
            if resolved is not None:
                return resolved
        decorated = self._resolve_decorated_name(working, draft)
        if decorated is not None:
            return decorated
        return None

    def _strip_suffixes(self, name: str, draft: ItemDraft) -> tuple[str, ItemDraft]:
        working = name
        wear = draft.wear
        series = draft.crate_series
        while True:
            changed = False
            if wear is None:
                match = _WEAR_RE.match(working)
                if match is not None:
                    wear_id = WEAR_IDS_BY_NAME.get(match.group("wear").lower())
                    if wear_id is not None:
                        wear = wear_id
                        working = match.group("name").strip()
                        changed = True
            if series is None:
                match = _NUMBER_RE.match(working)
                if match is not None and self._is_series_label(match.group("name")):
                    series = int(match.group("number"))
                    working = match.group("name").strip()
                    if working.lower().endswith(" series"):
                        working = working[:-7].rstrip()
                    changed = True
            if not changed:
                break
        if working == name:
            return working, draft
        return working, replace(draft, wear=wear, crate_series=series)

    def _is_series_label(self, name: str) -> bool:
        label = name.lower()
        if label.endswith((" series", " crate", " case")):
            return True
        definition = self.schema.get_defindex_by_name(name)
        entry = (
            self.schema.get_items_game_item_by_defindex(definition)
            if definition is not None
            else None
        )
        return bool(
            entry and entry.static_attrs and "set supply crate series" in entry.static_attrs
        )

    def _tool_definition(self, name: str, fallback: int, specific: str | None = None) -> int:
        if specific is not None:
            found = self.schema.get_defindex_by_name(specific)
            if found is not None:
                return found
        found = self.schema.get_defindex_by_name(name)
        return fallback if found is None else found

    def _try_parse_tool(
        self, working: str, draft: ItemDraft, budget: list[int], definition_hint: int | None
    ) -> ItemDraft | None:
        lowered = working.lower()
        if lowered.endswith(" strangifier chemistry set"):
            target_name = working[: -len(" Strangifier Chemistry Set")].strip()
            state = replace(draft)
            state.defindex = (
                definition_hint
                if definition_hint is not None
                else self._tool_definition("Strangifier Chemistry Set", 20005)
            )
            state.quality = 6
            state.output_quality = 6
            if target_name:
                state.target_defindex = self._resolve_nested_defindex(target_name, budget)
                if state.target_defindex is None:
                    return None
            lookup = getattr(self.schema, "get_recipe_output_definition", None)
            if (
                definition_hint is not None
                and state.target_defindex is not None
                and lookup is not None
            ):
                state.output_defindex = lookup(definition_hint, state.target_defindex)
            if state.output_defindex is None:
                state.output_defindex = self._tool_definition("Strangifier", 6522)
            return state

        if lowered.endswith(" chemistry set"):
            prefix = working[: -len(" Chemistry Set")].strip()
            if prefix.lower().startswith("collector's "):
                output_name = prefix[12:].strip()
                output_defindex = self._resolve_nested_defindex(output_name, budget)
                if output_defindex is None:
                    return None
                state = replace(draft)
                state.defindex = (
                    definition_hint
                    if definition_hint is not None
                    else self._tool_definition("Chemistry Set", 20006)
                )
                state.quality = 6
                state.output_defindex = output_defindex
                quality = self.schema.get_quality_by_name("Collector's")
                state.output_quality = 14 if quality is None else quality
                return state

        if lowered.endswith(" unusualifier"):
            target_name = working[: -len(" Unusualifier")].strip()
            if not target_name:
                return None
            target_defindex = self._resolve_nested_defindex(target_name, budget)
            if target_defindex is None:
                return None
            state = replace(draft)
            state.defindex = (
                definition_hint
                if definition_hint is not None
                else self._tool_definition("Unusualifier", 9258, working)
            )
            state.quality = 5
            state.target_defindex = target_defindex
            return state

        if lowered.endswith(" strangifier"):
            target_name = working[: -len(" Strangifier")].strip()
            if not target_name:
                return None
            target_defindex = self._resolve_tool_target(target_name, budget, definition_hint)
            if target_defindex is None:
                return None
            state = replace(draft)
            state.defindex = (
                definition_hint
                if definition_hint is not None
                else self._tool_definition("Strangifier", 6522, working)
            )
            state.quality = 6
            state.target_defindex = target_defindex
            return state

        if lowered.endswith(" kit fabricator"):
            prefix = working[: -len(" Kit Fabricator")].strip()
            tier_state = replace(draft)
            target_name = self._strip_killstreak_prefix(prefix, tier_state)
            if tier_state.killstreak_tier == 0:
                return None
            state = replace(tier_state)
            state.defindex = (
                definition_hint
                if definition_hint is not None
                else self._tool_definition(
                    f"{KILLSTREAK_TIER_NAMES[state.killstreak_tier]} Kit Fabricator",
                    _KIT_FABRICATOR_DEFINDEX_BY_TIER[state.killstreak_tier],
                )
            )
            state.quality = 6
            state.output_defindex = _KILLSTREAK_OUTPUT_BY_TIER[state.killstreak_tier]
            state.output_quality = 6
            if target_name:
                state.target_defindex = self._resolve_nested_defindex(target_name, budget)
                if state.target_defindex is None:
                    return None
            return state

        if definition_hint is not None and lowered.endswith(" kit"):
            state = replace(draft)
            target_name = self._strip_killstreak_prefix(working[:-4].strip(), state)
            if state.killstreak_tier and target_name:
                entry = self.schema.get_schema_item_by_defindex(definition_hint)
                if entry is not None and self._fold_hinted_name(
                    entry.item_name
                ) == self._fold_hinted_name(f"{target_name} Kit"):
                    return None
                state.target_defindex = self._resolve_tool_target(
                    target_name, budget, definition_hint
                )
                if state.target_defindex is None:
                    raise SchemaLookupError("No schema mapping for observed tool target")
                state.defindex = definition_hint
                state.quality = 6
                return state
        return None

    def _resolve_tool_target(
        self, target: str, budget: list[int], definition_hint: int | None
    ) -> int | None:
        if definition_hint is not None:
            entry = self.schema.get_items_game_item_by_defindex(definition_hint)
            if entry is not None:
                static = (entry.static_attrs or {}).get("tool target item")
                if static is not None:
                    return parse_amount(static, field="catalog tool target")
                attribute = (entry.attributes or {}).get("tool target item")
                if attribute is not None:
                    return parse_amount(attribute.value, field="catalog tool target")
        return self._resolve_nested_defindex(target, budget)

    def _strip_killstreak_prefix(self, name: str, draft: ItemDraft) -> str:
        sorted_tiers = sorted(KILLSTREAK_TIER_NAMES.items(), key=lambda item: -len(item[1]))
        for tier, tier_name in sorted_tiers:
            prefix = f"{tier_name} "
            if name.startswith(prefix):
                draft.killstreak_tier = int(tier)
                return name[len(prefix) :].strip()
        return name

    def _resolve_nested_defindex(self, name: str, budget: list[int] | None = None) -> int | None:
        nested = self._parse_with_state(
            name, ItemDraft(source="market_hash_name"), [512] if budget is None else budget
        )
        if nested is None:
            return None
        self._finalize(nested)
        return nested.defindex

    @staticmethod
    def _fold_hinted_name(name: str) -> str:
        words = " ".join(name.casefold().split()).removeprefix("the ")
        return "".join(
            char for char in unicodedata.normalize("NFD", words) if not unicodedata.combining(char)
        )

    def _resolve_direct_name(
        self, working: str, draft: ItemDraft, definition_hint: int | None
    ) -> ItemDraft | None:
        if definition_hint is not None:
            entry = self.schema.get_schema_item_by_defindex(definition_hint)
            if entry is not None and self._fold_hinted_name(working) == self._fold_hinted_name(
                entry.item_name
            ):
                return replace(draft, defindex=definition_hint)
        if draft.australium:
            lookup = getattr(self.schema, "get_australium_defindex_by_name", None)
            if lookup is not None and (definition := lookup(working)) is not None:
                return replace(draft, defindex=definition)
        if draft.crate_series is not None:
            lookup = getattr(self.schema, "get_crate_definition", None)
            if (
                lookup is not None
                and (definition := lookup(working, draft.crate_series)) is not None
            ):
                return replace(draft, defindex=definition)
        direct = self.schema.get_defindex_by_name(working)
        if direct is not None:
            return replace(draft, defindex=direct)
        return None

    def _resolve_hinted_decorated_name(
        self, working: str, draft: ItemDraft, definition: int
    ) -> ItemDraft | None:
        lookup = getattr(self.schema, "get_decorated_definition_with_hint", None)
        if lookup is None:
            return None
        kits = {
            kit
            for paint, name in self._name_splits(working)
            if (kit := lookup(paint, name, definition)) is not None
        }
        if len(kits) > 1:
            raise SchemaLookupError("Ambiguous decorated name split")
        return replace(draft, defindex=definition, paintkit_id=kits.pop()) if kits else None

    def _resolve_decorated_name(self, working: str, draft: ItemDraft) -> ItemDraft | None:
        splits = self._name_splits(working)
        lookup = getattr(self.schema, "get_decorated_definition", None)
        if lookup is not None:
            matches = {
                match for prefix, name in splits if (match := lookup(prefix, name)) is not None
            }
            if len(matches) > 1:
                raise SchemaLookupError("Ambiguous decorated name split")
            if matches:
                definition, paintkit = matches.pop()
                return replace(draft, defindex=definition, paintkit_id=paintkit)
        for prefix, item_name in splits:
            paintkit = self.schema.get_paintkit_by_name(prefix)
            if paintkit is None:
                continue
            definition = self.schema.get_defindex_by_name(item_name)
            if definition is not None:
                return replace(draft, defindex=definition, paintkit_id=paintkit)
        return None

    def _prefix_branches(self, working: str, draft: ItemDraft) -> list[tuple[str, ItemDraft]]:
        branches: list[tuple[str, ItemDraft]] = []
        lowered = working.lower()

        for prefix in ("non-tradable ", "non tradable ", "untradable "):
            if lowered.startswith(prefix) and draft.tradable:
                state = replace(draft)
                state.tradable = False
                branches.append((working[len(prefix) :].strip(), state))

        for prefix in ("non-craftable ", "non craftable ", "uncraftable "):
            if lowered.startswith(prefix) and draft.craftable:
                state = replace(draft)
                state.craftable = False
                branches.append((working[len(prefix) :].strip(), state))

        if lowered.startswith("festivized ") and not draft.festivized:
            state = replace(draft)
            state.festivized = True
            branches.append((working[11:].strip(), state))

        if lowered.startswith("australium ") and not draft.australium:
            state = replace(draft)
            state.australium = True
            branches.append((working[11:].strip(), state))

        if draft.killstreak_tier == 0:
            for tier, tier_name in sorted(
                KILLSTREAK_TIER_NAMES.items(), key=lambda item: -len(item[1])
            ):
                prefix = f"{tier_name.lower()} "
                if lowered.startswith(prefix):
                    state = replace(draft)
                    state.killstreak_tier = int(tier)
                    branches.append((working[len(prefix) :].strip(), state))

        splits = list(reversed(self._name_splits(working)))
        for prefix, rest in splits:
            quality_id = self.schema.get_quality_by_name(prefix.lower())
            if quality_id is not None:
                state = replace(draft)
                if self._apply_quality(state, quality_id):
                    branches.append((rest, state))
        if draft.effect_id is None:
            for prefix, rest in splits:
                effect_id = self.schema.get_effect_by_name(prefix.lower())
                if effect_id is not None:
                    branches.append((rest, replace(draft, effect_id=effect_id)))

        return branches

    def _apply_quality(self, draft: ItemDraft, quality_id: int) -> bool:
        if draft.quality == -1:
            draft.quality = quality_id
            return True
        if draft.quality == quality_id:
            return False
        if draft.quality == 11 and draft.elevated_quality is None:
            draft.elevated_quality = 11
            draft.quality = quality_id
            return True
        return False

    def _finalize(self, draft: ItemDraft) -> None:
        if draft.defindex == -1:
            raise ParseError("Unable to resolve defindex from market_hash_name")
        if draft.output_defindex is not None and draft.output_quality is None:
            output_item = self.schema.get_schema_item_by_defindex(draft.output_defindex)
            draft.output_quality = output_item.item_quality if output_item is not None else 6
        if draft.quality == -1:
            if draft.paintkit_id is not None:
                draft.quality = 15
            elif draft.effect_id is not None:
                draft.quality = 5
            else:
                schema_item = self.schema.get_schema_item_by_defindex(draft.defindex)
                draft.quality = schema_item.item_quality if schema_item is not None else 6


def parse_market_hash_name(name: str, schema: SchemaProvider) -> Item:
    return MarketHashNameParser(schema).parse_item(name)


def parse_market_hash_name_result(name: str, schema: SchemaProvider) -> MarketHashNameParseResult:
    return MarketHashNameParser(schema).parse_result(name)


def market_hash_name_to_sku(
    name: str,
    schema: SchemaProvider,
    *,
    include_nonstandard: bool = False,
) -> str:
    item = parse_market_hash_name(name, schema)
    return item.to_sku(include_nonstandard=include_nonstandard)


def market_hash_name_to_base_key(name: str, schema: SchemaProvider) -> str:
    return parse_market_hash_name(name, schema).to_base_key()


def market_hash_name_to_full_key(name: str, schema: SchemaProvider) -> str:
    return parse_market_hash_name(name, schema).to_full_key()


def market_hash_name_to_display_name(
    name: str,
    schema: SchemaProvider,
    *,
    proper: bool = True,
) -> str:
    from steamcall_tf2_identity.naming import NameFormatter

    item = parse_market_hash_name(name, schema)
    return NameFormatter(schema).format_name(item, proper=proper)
