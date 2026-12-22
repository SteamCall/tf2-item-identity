from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from functools import total_ordering
from typing import Any

from ..policies import MatchPolicy


def _uint(n: int, name: str, low: int = 0, high: int = 4294967295) -> None:
    if not isinstance(n, int) or isinstance(n, bool) or not low <= n <= high:
        raise ValueError(f"{name} must be an integer in [{low}, {high}]")


@total_ordering
@dataclass(frozen=True, slots=True)
class RecipeInput:
    quality: int
    quantity: int
    defindex: int | None = None
    killstreak_tier: int | None = None

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, RecipeInput):
            return NotImplemented
        return _recipe_input_sort_key(self) < _recipe_input_sort_key(other)

    def __post_init__(self) -> None:
        _uint(self.quantity, "recipe quantity", 1)
        _uint(self.quality, "quality")
        if self.defindex is not None:
            _uint(self.defindex, "defindex")
        if self.killstreak_tier is not None:
            _uint(self.killstreak_tier, "tier", 0, 3)


def _recipe_input_sort_key(value: RecipeInput) -> tuple[int, int, int, int, int]:
    return (
        value.quality,
        value.quantity,
        1 if value.defindex is None else 0,
        -1 if value.defindex is None else value.defindex,
        -1 if value.killstreak_tier is None else int(value.killstreak_tier),
    )


@dataclass(frozen=True, order=True, slots=True)
class SpellRef:
    defindex: int
    value: int

    def __post_init__(self) -> None:
        _uint(self.defindex, "spell defindex")
        _uint(self.value, "spell value")


@dataclass(frozen=True, slots=True)
class ItemCore:
    defindex: int
    quality: int
    craftable: bool = True
    tradable: bool = True
    australium: bool = False
    festivized: bool = False
    killstreak_tier: int = 0
    effect_id: int | None = None
    paintkit_id: int | None = None
    wear: int | None = None
    target_defindex: int | None = None
    output_defindex: int | None = None
    output_quality: int | None = None
    elevated_quality: int | None = None
    crate_series: int | None = None

    def __post_init__(self) -> None:
        _uint(self.defindex, "defindex")
        _uint(self.quality, "quality")
        _uint(self.killstreak_tier, "tier", 0, 3)
        if self.wear is not None:
            _uint(self.wear, "wear", 1, 5)
        for flag in (self.craftable, self.tradable, self.australium, self.festivized):
            if type(flag) is not bool:
                raise ValueError("Flag must be boolean")
        for value in (
            self.effect_id,
            self.paintkit_id,
            self.target_defindex,
            self.output_defindex,
            self.output_quality,
            self.elevated_quality,
            self.crate_series,
        ):
            if value is not None:
                _uint(value, "core attribute")


@dataclass(frozen=True, slots=True)
class ItemExtra:
    paint_id: int | None = None
    spells: tuple[SpellRef, ...] = ()
    strange_parts: tuple[int, ...] = ()
    sheen_id: int | None = None
    killstreaker_id: int | None = None
    craft_number: int | None = None
    uses_remaining: int | None = None
    uses_total: int | None = None
    recipe_inputs: tuple[RecipeInput, ...] = ()
    quantity: int = 1

    def __post_init__(self) -> None:
        _uint(self.quantity, "quantity", 1)
        for n in (
            self.paint_id,
            self.sheen_id,
            self.killstreaker_id,
            self.craft_number,
            self.uses_remaining,
            self.uses_total,
        ):
            if n is not None:
                _uint(n, "extra attribute")
        if (
            self.uses_total is not None
            and self.uses_remaining is not None
            and self.uses_remaining > self.uses_total
        ):
            raise ValueError("Remaining uses exceed total")
        for name, values, kind in (
            ("spells", self.spells, SpellRef),
            ("strange_parts", self.strange_parts, int),
            ("recipe_inputs", self.recipe_inputs, RecipeInput),
        ):
            if (
                not isinstance(values, tuple)
                or len(values) > 128
                or any(not isinstance(v, kind) for v in values)
            ):
                raise ValueError(f"Expected a tuple of at most 128 valid {name}")
        for part in self.strange_parts:
            _uint(part, "strange part")
        if self.spells:
            object.__setattr__(self, "spells", tuple(sorted(set(self.spells))))
        if self.strange_parts:
            object.__setattr__(self, "strange_parts", tuple(sorted(set(self.strange_parts))))
        if self.recipe_inputs:
            object.__setattr__(
                self, "recipe_inputs", tuple(sorted(self.recipe_inputs, key=_recipe_input_sort_key))
            )


@dataclass(frozen=True, slots=True)
class ItemMeta:
    asset_id: str | None = None
    original_id: str | None = None
    level: int | None = None
    custom_name: str | None = None
    custom_description: str | None = None
    source: str | None = None
    market_definition_alias: bool = False

    def __post_init__(self) -> None:
        if type(self.market_definition_alias) is not bool:
            raise ValueError("market_definition_alias must be a bool")


@dataclass(frozen=True, slots=True)
class Item:
    core: ItemCore
    extra: ItemExtra = ItemExtra()
    meta: ItemMeta = ItemMeta()

    def __post_init__(self) -> None:
        if (
            not isinstance(self.core, ItemCore)
            or not isinstance(self.extra, ItemExtra)
            or not isinstance(self.meta, ItemMeta)
        ):
            raise ValueError("Expected ItemCore, ItemExtra and ItemMeta")

    @classmethod
    def from_flat_dict(cls, data: Mapping[str, Any]) -> Item:
        """Load a typed Python mapping without implicit truthiness or numeric truncation."""
        values = dict(data)

        def take(model: type[Any]) -> dict[str, Any]:
            return {k: values.pop(k) for k in model.__dataclass_fields__ if k in values}

        core = take(ItemCore)
        extra = take(ItemExtra)
        meta = take(ItemMeta)
        if values:
            raise ValueError("Unknown item field")
        if not {"defindex", "quality"} <= core.keys():
            raise ValueError("Missing identity header")
        for k in ("spells", "strange_parts", "recipe_inputs"):
            if k in extra and isinstance(extra[k], list):
                extra[k] = tuple(extra[k])
        return cls(ItemCore(**core), ItemExtra(**extra), ItemMeta(**meta))

    def to_flat_dict(self, *, include_meta: bool = True) -> dict[str, Any]:
        data: dict[str, Any] = {
            "defindex": self.core.defindex,
            "quality": self.core.quality,
            "craftable": self.core.craftable,
            "tradable": self.core.tradable,
            "australium": self.core.australium,
            "festivized": self.core.festivized,
            "killstreak_tier": self.core.killstreak_tier,
            "effect_id": self.core.effect_id,
            "paintkit_id": self.core.paintkit_id,
            "wear": self.core.wear,
            "target_defindex": self.core.target_defindex,
            "output_defindex": self.core.output_defindex,
            "output_quality": self.core.output_quality,
            "elevated_quality": self.core.elevated_quality,
            "crate_series": self.core.crate_series,
            "paint_id": self.extra.paint_id,
            "spells": self.extra.spells,
            "strange_parts": self.extra.strange_parts,
            "sheen_id": self.extra.sheen_id,
            "killstreaker_id": self.extra.killstreaker_id,
            "craft_number": self.extra.craft_number,
            "uses_remaining": self.extra.uses_remaining,
            "uses_total": self.extra.uses_total,
            "recipe_inputs": self.extra.recipe_inputs,
            "quantity": self.extra.quantity,
        }
        if include_meta:
            data.update(
                {
                    "asset_id": self.meta.asset_id,
                    "original_id": self.meta.original_id,
                    "level": self.meta.level,
                    "custom_name": self.meta.custom_name,
                    "custom_description": self.meta.custom_description,
                    "source": self.meta.source,
                }
            )
            if self.meta.market_definition_alias:
                data["market_definition_alias"] = True
        return data

    def to_sku(self, *, include_nonstandard: bool = False) -> str:
        from steamcall_tf2_identity.codecs.sku import SKU

        return SKU.to_string(self, include_nonstandard=include_nonstandard)

    def to_variant_key(self) -> str:
        """Stable intrinsic projection, independent of quantity, uses, craft number and lock."""
        from ..policies import VARIANT_V1

        return self.to_match_key(VARIANT_V1)

    def to_base_key(self) -> str:
        from steamcall_tf2_identity.codecs.keys import Keys

        return Keys.to_base_key(self)

    def to_full_key(self) -> str:
        from steamcall_tf2_identity.codecs.keys import Keys

        return Keys.to_full_key(self)

    def to_match_key(self, policy: str | MatchPolicy = "pricing") -> str:
        from steamcall_tf2_identity.codecs.keys import Keys

        return Keys.to_match_key(self, policy=policy)
