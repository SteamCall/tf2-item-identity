from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from steamcall_tf2_identity.errors import ParseError
from steamcall_tf2_identity.model.item import Item

from ._reader import read


@dataclass(frozen=True, slots=True)
class SKUProjection:
    sku: str
    omitted_fields: tuple[str, ...]
    inferred_fields: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class SKUParseResult:
    """Decoded SKU and the limits of its representation."""

    item: Item
    unknown_traits: tuple[str, ...]
    ignored_token_count: int


class SKU:
    @staticmethod
    def _coerce_item(value: Item | Mapping[str, Any]) -> Item:
        if isinstance(value, Item):
            return value
        if isinstance(value, Mapping):
            return Item.from_flat_dict(value)
        raise TypeError(f"Unsupported item type: {type(value)!r}")

    @classmethod
    def to_string(
        cls,
        item: Item | Mapping[str, Any],
        *,
        include_nonstandard: bool = False,
    ) -> str:
        resolved = cls._coerce_item(item)
        if resolved.meta.market_definition_alias:
            raise ParseError("A market definition alias requires a pricing or listing key")
        core = resolved.core
        extra = resolved.extra
        if core.quality < 0 or core.defindex < 0:
            raise ParseError("Incomplete identity")

        parts = [str(core.defindex), str(core.quality)]
        if core.effect_id is not None:
            parts.append(f"u{core.effect_id}")
        if core.australium:
            parts.append("australium")
        if not core.craftable:
            parts.append("uncraftable")
        if not core.tradable:
            parts.append("untradable")
        if extra.paint_id is not None:
            parts.append(f"p{extra.paint_id}")
        if core.wear is not None:
            parts.append(f"w{core.wear}")
        if core.paintkit_id is not None:
            parts.append(f"pk{core.paintkit_id}")
        if core.elevated_quality == 11:
            parts.append("strange")
        if core.killstreak_tier:
            parts.append(f"kt-{core.killstreak_tier}")
        if extra.sheen_id is not None:
            parts.append(f"ks-{extra.sheen_id}")
        if extra.killstreaker_id is not None:
            parts.append(f"ke-{extra.killstreaker_id}")
        if core.target_defindex is not None:
            parts.append(f"td-{core.target_defindex}")
        if core.festivized:
            parts.append("festive")
        if core.crate_series is not None:
            parts.append(f"c{core.crate_series}")
        if core.output_defindex is not None:
            parts.append(f"od-{core.output_defindex}")
        if core.output_quality is not None:
            parts.append(f"oq-{core.output_quality}")
        if include_nonstandard and extra.craft_number is not None:
            parts.append(f"n{extra.craft_number}")
        return ";".join(parts)

    @classmethod
    def from_string(cls, sku: str, *, strict: bool = True) -> Item:
        return cls._parse(sku, strict=strict)

    @staticmethod
    def _parse(sku: str, *, strict: bool, ignored: list[None] | None = None) -> Item:
        try:
            return read(sku, sku=True, strict=strict, ignored=ignored)
        except ParseError:
            raise
        except (ValueError, TypeError) as exc:
            raise ParseError(str(exc)) from exc

    @classmethod
    def parse_result(cls, sku: str, *, strict: bool = True) -> SKUParseResult:
        """Report traits outside SKU and the number of skipped compatibility tokens."""
        ignored: list[None] = []
        item = cls._parse(sku, strict=strict, ignored=ignored)
        unknown: tuple[str, ...] = (
            "spells",
            "strange_parts",
            "uses_remaining",
            "uses_total",
            "recipe_inputs",
            "quantity",
            "asset_id",
            "original_id",
            "level",
            "custom_name",
            "custom_description",
        )
        if item.extra.craft_number is None:
            unknown += ("craft_number",)
        if item.core.elevated_quality is None:
            unknown += ("elevated_quality",)
        return SKUParseResult(item, unknown, len(ignored))

    @classmethod
    def project(cls, item: Item, *, include_nonstandard: bool = False) -> SKUProjection:
        """List every changed field except metadata, which is always outside SKU."""
        sku = cls.to_string(item, include_nonstandard=include_nonstandard)
        recovered = cls.from_string(sku).to_flat_dict(include_meta=False)
        return SKUProjection(
            sku,
            tuple(k for k, v in item.to_flat_dict(include_meta=False).items() if recovered[k] != v),
        )

    parse = from_string
    from_object = to_string
