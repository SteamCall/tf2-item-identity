from __future__ import annotations

import re
from dataclasses import dataclass

from steamcall_tf2_identity.enums import KILLSTREAK_TIER_NAMES, WEAR_IDS_BY_NAME
from steamcall_tf2_identity.errors import ParseError
from steamcall_tf2_identity.model.draft import ItemDraft
from steamcall_tf2_identity.model.item import Item
from steamcall_tf2_identity.parsers.base import BaseParser
from steamcall_tf2_identity.providers.base import SchemaProvider

_NUMBER_RE = re.compile(r"^(?P<name>.+?)\s+#(?P<number>\d+)$")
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
    "paint_id",
    "spells",
    "strange_parts",
    "sheen_id",
    "killstreaker_id",
    "recipe_inputs",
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
    def __init__(self, schema: SchemaProvider):
        super().__init__(schema)
        self._quality_prefixes = self._sorted_unique_prefixes(self._iter_quality_names())
        self._effect_prefixes = self._sorted_unique_prefixes(self._iter_effect_names())

    def extract(self, raw: str) -> str:
        if not isinstance(raw, str) or len(raw) > 1024:
            raise ParseError("market_hash_name input must be a string")
        normalized = " ".join(raw.split())
        if not normalized:
            raise ParseError("market_hash_name input is empty")
        return normalized

    def parse(self, extracted: str, context: None = None) -> Item:
        return self.parse_result(extracted).item

    def parse_result(self, raw: str) -> MarketHashNameParseResult:
        normalized = self.extract(raw)
        parsed = self._parse_with_state(normalized, ItemDraft(source="market_hash_name"))
        if parsed is None:
            raise ParseError(f"Unable to parse market_hash_name: {raw!r}")
        self._finalize(parsed)
        return MarketHashNameParseResult(
            item=parsed.to_item(),
            lossy=True,
            unknown_traits=_UNKNOWN_TRAITS,
            normalized_name=normalized,
        )

    def _iter_quality_names(self) -> list[str]:
        qualities: list[str] = []
        mapping = getattr(self.schema, "qualities_by_name", None)
        if isinstance(mapping, dict):
            qualities.extend(str(name) for name in mapping.keys())
        memory = getattr(self.schema, "memory", None)
        if memory is not None:
            memory_mapping = getattr(memory, "qualities_by_name", None)
            if isinstance(memory_mapping, dict):
                qualities.extend(str(name) for name in memory_mapping.keys())
        if not qualities:
            qualities = [
                "normal",
                "genuine",
                "vintage",
                "unusual",
                "unique",
                "community",
                "valve",
                "self-made",
                "strange",
                "haunted",
                "collector's",
                "decorated weapon",
            ]
        return qualities

    def _iter_effect_names(self) -> list[str]:
        effects: list[str] = []
        mapping = getattr(self.schema, "effects_by_name", None)
        if isinstance(mapping, dict):
            effects.extend(str(name) for name in mapping.keys())
        memory = getattr(self.schema, "memory", None)
        if memory is not None:
            memory_mapping = getattr(memory, "effects_by_name", None)
            if isinstance(memory_mapping, dict):
                effects.extend(str(name) for name in memory_mapping.keys())
        return effects

    def _sorted_unique_prefixes(self, values: list[str]) -> list[str]:
        normalized = {" ".join(value.strip().lower().split()) for value in values if value}
        return sorted(normalized, key=len, reverse=True)

    def _copy_draft(self, draft: ItemDraft) -> ItemDraft:
        copied = ItemDraft(
            defindex=draft.defindex,
            quality=draft.quality,
            craftable=draft.craftable,
            tradable=draft.tradable,
            australium=draft.australium,
            festivized=draft.festivized,
            killstreak_tier=draft.killstreak_tier,
            effect_id=draft.effect_id,
            paintkit_id=draft.paintkit_id,
            wear=draft.wear,
            target_defindex=draft.target_defindex,
            output_defindex=draft.output_defindex,
            output_quality=draft.output_quality,
            elevated_quality=draft.elevated_quality,
            crate_series=draft.crate_series,
            paint_id=draft.paint_id,
            sheen_id=draft.sheen_id,
            killstreaker_id=draft.killstreaker_id,
            craft_number=draft.craft_number,
            uses_remaining=draft.uses_remaining,
            uses_total=draft.uses_total,
            quantity=draft.quantity,
            asset_id=draft.asset_id,
            original_id=draft.original_id,
            level=draft.level,
            custom_name=draft.custom_name,
            custom_description=draft.custom_description,
            source=draft.source,
        )
        copied.spells = list(draft.spells)
        copied.strange_parts = list(draft.strange_parts)
        copied.recipe_inputs = list(draft.recipe_inputs)
        return copied

    def _parse_with_state(self, name: str, draft: ItemDraft) -> ItemDraft | None:
        working, draft = self._strip_suffixes(name, draft)

        tool = self._try_parse_tool(working, draft)
        if tool is not None:
            return tool

        direct = self._resolve_direct_name(working, draft)
        if direct is not None:
            return direct

        for next_name, next_draft in self._prefix_branches(working, draft):
            resolved = self._parse_with_state(next_name, next_draft)
            if resolved is not None:
                return resolved
        decorated = self._resolve_decorated_name(working, draft)
        if decorated is not None:
            return decorated
        return None

    def _strip_suffixes(self, name: str, draft: ItemDraft) -> tuple[str, ItemDraft]:
        working = name
        state = self._copy_draft(draft)
        while True:
            changed = False
            if state.wear is None:
                match = _WEAR_RE.match(working)
                if match is not None:
                    wear_id = WEAR_IDS_BY_NAME.get(match.group("wear").lower())
                    if wear_id is not None:
                        state.wear = wear_id
                        working = match.group("name").strip()
                        changed = True
            if state.crate_series is None:
                match = _NUMBER_RE.match(working)
                if match is not None:
                    state.crate_series = int(match.group("number"))
                    working = match.group("name").strip()
                    if working.lower().endswith(" series"):
                        working = working[:-7].rstrip()
                    changed = True
            if not changed:
                break
        return working, state

    def _try_parse_tool(self, working: str, draft: ItemDraft) -> ItemDraft | None:
        lowered = working.lower()
        if lowered.endswith(" strangifier chemistry set"):
            target_name = working[: -len(" Strangifier Chemistry Set")].strip()
            state = self._copy_draft(draft)
            state.defindex = self.schema.get_defindex_by_name("Strangifier Chemistry Set") or 20005
            state.quality = 6
            state.output_defindex = self.schema.get_defindex_by_name("Strangifier") or 6522
            state.output_quality = 6
            if target_name:
                state.target_defindex = self._resolve_nested_defindex(target_name)
                if state.target_defindex is None:
                    return None
            return state

        if lowered.endswith(" chemistry set"):
            prefix = working[: -len(" Chemistry Set")].strip()
            if prefix.lower().startswith("collector's "):
                output_name = prefix[12:].strip()
                output_defindex = self._resolve_nested_defindex(output_name)
                if output_defindex is None:
                    return None
                state = self._copy_draft(draft)
                state.defindex = self.schema.get_defindex_by_name("Chemistry Set") or 20006
                state.quality = 6
                state.output_defindex = output_defindex
                state.output_quality = self.schema.get_quality_by_name("Collector's") or 14
                return state

        if lowered.endswith(" unusualifier"):
            target_name = working[: -len(" Unusualifier")].strip()
            if not target_name:
                return None
            target_defindex = self._resolve_nested_defindex(target_name)
            if target_defindex is None:
                return None
            state = self._copy_draft(draft)
            state.defindex = (
                self.schema.get_defindex_by_name(working)
                or self.schema.get_defindex_by_name("Unusualifier")
                or 9258
            )
            state.quality = 5
            state.target_defindex = target_defindex
            return state

        if lowered.endswith(" strangifier"):
            target_name = working[: -len(" Strangifier")].strip()
            if not target_name:
                return None
            target_defindex = self._resolve_nested_defindex(target_name)
            if target_defindex is None:
                return None
            state = self._copy_draft(draft)
            state.defindex = (
                self.schema.get_defindex_by_name(working)
                or self.schema.get_defindex_by_name("Strangifier")
                or 6522
            )
            state.quality = 6
            state.target_defindex = target_defindex
            return state

        if lowered.endswith(" kit fabricator"):
            prefix = working[: -len(" Kit Fabricator")].strip()
            tier_state = self._copy_draft(draft)
            target_name = self._strip_killstreak_prefix(prefix, tier_state)
            if tier_state.killstreak_tier == 0:
                return None
            state = self._copy_draft(tier_state)
            state.defindex = (
                self.schema.get_defindex_by_name(
                    f"{KILLSTREAK_TIER_NAMES[state.killstreak_tier]} Kit Fabricator"
                )
                or _KIT_FABRICATOR_DEFINDEX_BY_TIER[state.killstreak_tier]
            )
            state.quality = 6
            state.output_defindex = _KILLSTREAK_OUTPUT_BY_TIER[state.killstreak_tier]
            state.output_quality = 6
            if target_name:
                state.target_defindex = self._resolve_nested_defindex(target_name)
                if state.target_defindex is None:
                    return None
            return state

        return None

    def _strip_killstreak_prefix(self, name: str, draft: ItemDraft) -> str:
        sorted_tiers = sorted(KILLSTREAK_TIER_NAMES.items(), key=lambda item: -len(item[1]))
        for tier, tier_name in sorted_tiers:
            prefix = f"{tier_name} "
            if name.startswith(prefix):
                draft.killstreak_tier = int(tier)
                return name[len(prefix) :].strip()
        return name

    def _resolve_nested_defindex(self, name: str) -> int | None:
        nested = self._parse_with_state(name, ItemDraft(source="market_hash_name"))
        if nested is None:
            return None
        self._finalize(nested)
        return nested.defindex

    def _resolve_direct_name(self, working: str, draft: ItemDraft) -> ItemDraft | None:
        state = self._copy_draft(draft)
        direct = self.schema.get_defindex_by_name(working)
        if direct is not None:
            state.defindex = direct
            return state
        return None

    def _resolve_decorated_name(self, working: str, draft: ItemDraft) -> ItemDraft | None:
        state = self._copy_draft(draft)
        schema_items = getattr(self.schema, "schema_items", None)
        if not isinstance(schema_items, dict):
            memory = getattr(self.schema, "memory", None)
            schema_items = getattr(memory, "schema_items", {}) if memory is not None else {}

        for schema_item in sorted(schema_items.values(), key=lambda item: -len(item.item_name)):
            item_name = schema_item.item_name
            if working == item_name:
                state.defindex = schema_item.defindex
                return state
            if not working.endswith(f" {item_name}"):
                continue
            prefix = working[: -len(item_name)].strip()
            if not prefix:
                continue
            paintkit = self.schema.get_paintkit_by_name(prefix)
            if paintkit is None:
                continue
            state.defindex = self.schema.get_defindex_by_name(item_name) or schema_item.defindex
            state.paintkit_id = paintkit
            return state
        return None

    def _prefix_branches(self, working: str, draft: ItemDraft) -> list[tuple[str, ItemDraft]]:
        branches: list[tuple[str, ItemDraft]] = []
        lowered = working.lower()

        for prefix in ("non-tradable ", "non tradable ", "untradable "):
            if lowered.startswith(prefix) and draft.tradable:
                state = self._copy_draft(draft)
                state.tradable = False
                branches.append((working[len(prefix) :].strip(), state))

        for prefix in ("non-craftable ", "non craftable ", "uncraftable "):
            if lowered.startswith(prefix) and draft.craftable:
                state = self._copy_draft(draft)
                state.craftable = False
                branches.append((working[len(prefix) :].strip(), state))

        if lowered.startswith("festivized ") and not draft.festivized:
            state = self._copy_draft(draft)
            state.festivized = True
            branches.append((working[11:].strip(), state))

        if lowered.startswith("australium ") and not draft.australium:
            state = self._copy_draft(draft)
            state.australium = True
            branches.append((working[11:].strip(), state))

        if draft.killstreak_tier == 0:
            for tier, tier_name in sorted(
                KILLSTREAK_TIER_NAMES.items(), key=lambda item: -len(item[1])
            ):
                prefix = f"{tier_name.lower()} "
                if lowered.startswith(prefix):
                    state = self._copy_draft(draft)
                    state.killstreak_tier = int(tier)
                    branches.append((working[len(prefix) :].strip(), state))

        for quality_name in self._quality_prefixes:
            prefix = f"{quality_name} "
            if not lowered.startswith(prefix):
                continue
            quality_id = self.schema.get_quality_by_name(quality_name)
            if quality_id is None:
                continue
            state = self._copy_draft(draft)
            if not self._apply_quality(state, quality_id):
                continue
            branches.append((working[len(prefix) :].strip(), state))

        if draft.effect_id is None:
            for effect_name in self._effect_prefixes:
                prefix = f"{effect_name} "
                if not lowered.startswith(prefix):
                    continue
                effect_id = self.schema.get_effect_by_name(effect_name)
                if effect_id is None:
                    continue
                state = self._copy_draft(draft)
                state.effect_id = effect_id
                branches.append((working[len(prefix) :].strip(), state))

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
