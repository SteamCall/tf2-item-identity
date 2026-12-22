from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from functools import lru_cache
from typing import Any

from steamcall_tf2_identity.errors import KeyParseError, ParseError
from steamcall_tf2_identity.model.item import Item, RecipeInput
from steamcall_tf2_identity.normalize import get_policy, normalize_item

from ..policies import LISTING, PRICING, MatchPolicy
from ._reader import MAX_LENGTH, read


class Keys:
    VERSION = "i1"

    @staticmethod
    def _coerce_item(value: Item | Mapping[str, Any]) -> Item:
        if isinstance(value, Item):
            return value
        if isinstance(value, Mapping):
            return Item.from_flat_dict(value)
        raise TypeError(f"Unsupported item type: {type(value)!r}")

    @classmethod
    def to_base_key(cls, item: Item | Mapping[str, Any]) -> str:
        resolved = cls._coerce_item(item)
        core = resolved.core
        if core.quality < 0 or core.defindex < 0:
            raise KeyParseError("Incomplete identity")
        parts = [str(core.defindex), str(core.quality)]
        if core.effect_id is not None:
            parts.append(f"u{core.effect_id}")
        if core.australium:
            parts.append("a")
        if not core.craftable:
            parts.append("nc")
        if not core.tradable:
            parts.append("nt")
        if core.paintkit_id is not None:
            parts.append(f"pk{core.paintkit_id}")
        if core.wear is not None:
            parts.append(f"w{core.wear}")
        if core.killstreak_tier:
            parts.append(f"kt-{core.killstreak_tier}")
        if core.elevated_quality is not None:
            parts.append(f"eq-{core.elevated_quality}")
        if core.target_defindex is not None:
            parts.append(f"td-{core.target_defindex}")
        if core.festivized:
            parts.append("f")
        if core.crate_series is not None:
            parts.append(f"c{core.crate_series}")
        if core.output_defindex is not None:
            parts.append(f"od-{core.output_defindex}")
        if core.output_quality is not None:
            parts.append(f"oq-{core.output_quality}")
        return f"{cls.VERSION}:" + ";".join(parts)

    @staticmethod
    def _serialize_recipe_input(item: RecipeInput) -> str:
        defindex = "x" if item.defindex is None else str(item.defindex)
        killstreak = "x" if item.killstreak_tier is None else str(item.killstreak_tier)
        return f"{defindex}~{item.quality}~{item.quantity}~{killstreak}"

    @classmethod
    def to_full_key(cls, item: Item | Mapping[str, Any]) -> str:
        resolved = cls._coerce_item(item)
        if resolved.meta.market_definition_alias:
            raise KeyParseError("A market definition alias requires a pricing or listing key")
        base = cls.to_base_key(resolved)
        extra_parts: list[str] = []
        extra = resolved.extra
        if extra.paint_id is not None:
            extra_parts.append(f"p-{extra.paint_id}")
        if extra.sheen_id is not None:
            extra_parts.append(f"ks-{extra.sheen_id}")
        if extra.killstreaker_id is not None:
            extra_parts.append(f"ke-{extra.killstreaker_id}")
        if extra.spells:
            spells = ",".join(f"{spell.defindex}.{spell.value}" for spell in extra.spells)
            extra_parts.append(f"sp-{spells}")
        if extra.strange_parts:
            parts = ",".join(str(part) for part in extra.strange_parts)
            extra_parts.append(f"pt-{parts}")
        if extra.craft_number is not None:
            extra_parts.append(f"cn-{extra.craft_number}")
        if extra.uses_remaining is not None:
            extra_parts.append(f"ur-{extra.uses_remaining}")
        if extra.uses_total is not None:
            extra_parts.append(f"ut-{extra.uses_total}")
        if extra.recipe_inputs:
            recipe = ",".join(cls._serialize_recipe_input(value) for value in extra.recipe_inputs)
            extra_parts.append(f"ri-{recipe}")
        if extra.quantity != 1:
            extra_parts.append(f"q-{extra.quantity}")
        key = base if not extra_parts else f"{base}@" + ";".join(extra_parts)
        if len(key) > MAX_LENGTH:
            raise KeyParseError("Key exceeds the i1 length limit")
        return key

    @classmethod
    def to_match_key(
        cls, item: Item | Mapping[str, Any], policy: str | MatchPolicy = "pricing"
    ) -> str:
        profile = get_policy(policy)
        resolved = normalize_item(cls._coerce_item(item), policy=profile)
        if resolved.meta.market_definition_alias:
            if profile not in (PRICING, LISTING):
                raise KeyParseError("A market definition alias requires a pricing or listing key")
            return cls.to_base_key(resolved)
        if profile.include_asset_id and resolved.meta.asset_id is None:
            raise KeyParseError("Missing asset reference")
        key = cls.to_full_key(resolved)
        if resolved.meta.asset_id is not None:
            ref = resolved.meta.asset_id
            if (
                not isinstance(ref, str)
                or len(ref) > 128
                or not ref.isascii()
                or not ref
                or any(not (ch.isalnum() or ch in "_-") for ch in ref)
            ):
                raise KeyParseError("Invalid asset reference")
            key += f"#a-{ref}"
        return key

    @classmethod
    def to_sku(
        cls,
        value: str | Item | Mapping[str, Any],
        *,
        include_nonstandard: bool = False,
    ) -> str:
        item = cls.parse(value) if isinstance(value, str) else cls._coerce_item(value)
        return item.to_sku(include_nonstandard=include_nonstandard)

    @classmethod
    def parse(cls, value: str) -> Item:
        if not isinstance(value, str) or not value.startswith(f"{cls.VERSION}:"):
            raise KeyParseError("Expected an i1: key")
        if len(value) > MAX_LENGTH:
            raise KeyParseError("Key exceeds the i1 length limit")
        try:
            return read(value[len(cls.VERSION) + 1 :])
        except (ParseError, ValueError, TypeError) as exc:
            raise KeyParseError(str(exc)) from exc

    @classmethod
    def iter_parse(cls, keys: Iterable[str], *, cache_size: int = 256) -> Iterator[Item]:
        """Stream a batch in source order. The bounded cache dies with the iterator."""
        if type(cache_size) is not int or not 0 <= cache_size <= 4096:
            raise ValueError("cache_size must be between 0 and 4096")
        parse = lru_cache(maxsize=cache_size)(cls.parse)
        try:
            for key in keys:
                if not isinstance(key, str) or len(key) > MAX_LENGTH:
                    raise KeyParseError("Expected bounded string")
                yield parse(key) if cache_size and len(key) <= 512 else cls.parse(key)
        finally:
            parse.cache_clear()

    from_string = parse
