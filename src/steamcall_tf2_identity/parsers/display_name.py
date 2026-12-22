from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from steamcall_tf2_identity.errors import ParseError
from steamcall_tf2_identity.model.draft import ItemDraft
from steamcall_tf2_identity.model.item import Item
from steamcall_tf2_identity.parsers.base import BaseParser
from steamcall_tf2_identity.parsers.market_hash_name import MarketHashNameParser
from steamcall_tf2_identity.providers.base import SchemaProvider

_KILLSTREAK_KIT_DEFINDEX_BY_TIER = {
    1: 6527,
    2: 6523,
    3: 6526,
}

_KILLSTREAK_TIER_PREFIXES = (
    (3, "Professional Killstreak "),
    (2, "Specialized Killstreak "),
    (1, "Killstreak "),
)


@dataclass(frozen=True, slots=True)
class DisplayNameParseResult:
    item: Item
    lossy: bool
    unknown_traits: tuple[str, ...]
    normalized_name: str


class DisplayNameParser(BaseParser[str, str, None]):
    def __init__(self, schema: SchemaProvider):
        super().__init__(schema)
        self.market_hash_parser = MarketHashNameParser(schema)

    def extract(self, raw: str) -> str:
        if not isinstance(raw, str) or len(raw) > 1024:
            raise ParseError("display name input must be a string")
        normalized = " ".join(raw.split())
        if not normalized:
            raise ParseError("display name input is empty")
        return normalized

    def parse(self, extracted: str, context: None = None) -> Item:
        return self.parse_result(extracted).item

    def parse_result(self, raw: str) -> DisplayNameParseResult:
        normalized = self.extract(raw)

        elevated_strange = self._parse_elevated_strange_unusual(normalized)
        if elevated_strange is not None:
            return elevated_strange

        for candidate in self._iter_candidates(normalized):
            try:
                parsed = self.market_hash_parser.parse_result(candidate)
            except ParseError:
                continue

            draft = ItemDraft.from_item(parsed.item)
            if (
                draft.effect_id is not None
                and draft.paintkit_id is not None
                and draft.quality == 15
            ):
                # Formatter-emitted unusual decorated names encode the unusual effect directly
                # and therefore imply unusual quality rather than plain decorated quality.
                draft.quality = 5
            draft.source = "name"
            return DisplayNameParseResult(
                item=draft.to_item(),
                lossy=parsed.lossy,
                unknown_traits=parsed.unknown_traits,
                normalized_name=normalized,
            )

        parsed_kit = self._parse_killstreak_kit(normalized)
        if parsed_kit is not None:
            return parsed_kit

        raise ParseError(f"Unable to parse display name: {raw!r}")

    def _parse_elevated_strange_unusual(self, normalized: str) -> DisplayNameParseResult | None:
        if not normalized.startswith("Strange "):
            return None

        candidate = normalized[8:].strip()
        if not candidate:
            return None

        try:
            parsed = self.market_hash_parser.parse_result(candidate)
        except ParseError:
            return None

        if parsed.item.core.effect_id is None or parsed.item.core.quality != 5:
            return None

        draft = ItemDraft.from_item(parsed.item)
        draft.elevated_quality = 11
        draft.source = "name"
        return DisplayNameParseResult(
            item=draft.to_item(),
            lossy=parsed.lossy,
            unknown_traits=parsed.unknown_traits,
            normalized_name=normalized,
        )

    def _iter_candidates(self, normalized: str) -> Iterator[str]:
        yield normalized
        if normalized.startswith("The "):
            yield normalized[4:]

    def _parse_killstreak_kit(self, normalized: str) -> DisplayNameParseResult | None:
        if not normalized.endswith(" Kit") or normalized.endswith(" Kit Fabricator"):
            return None

        prefix = normalized[:-4].strip()
        tier = 0
        for candidate_tier, candidate_prefix in _KILLSTREAK_TIER_PREFIXES:
            if prefix.startswith(candidate_prefix):
                tier = candidate_tier
                prefix = prefix[len(candidate_prefix) :].strip()
                break
        if tier == 0 or not prefix:
            return None

        target_defindex = self.market_hash_parser._resolve_nested_defindex(prefix)
        if target_defindex is None:
            return None

        draft = ItemDraft(
            defindex=_KILLSTREAK_KIT_DEFINDEX_BY_TIER[tier],
            quality=6,
            killstreak_tier=tier,
            target_defindex=target_defindex,
            source="name",
        )
        return DisplayNameParseResult(
            item=draft.to_item(),
            lossy=True,
            unknown_traits=(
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
            ),
            normalized_name=normalized,
        )


def parse_display_name(name: str, schema: SchemaProvider) -> Item:
    return DisplayNameParser(schema).parse_item(name)


def parse_display_name_result(name: str, schema: SchemaProvider) -> DisplayNameParseResult:
    return DisplayNameParser(schema).parse_result(name)


def display_name_to_sku(name: str, schema: SchemaProvider) -> str:
    return parse_display_name(name, schema).to_sku()


def display_name_to_base_key(name: str, schema: SchemaProvider) -> str:
    return parse_display_name(name, schema).to_base_key()


def display_name_to_full_key(name: str, schema: SchemaProvider) -> str:
    return parse_display_name(name, schema).to_full_key()
