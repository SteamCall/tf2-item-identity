from __future__ import annotations

from collections.abc import Iterable, Sequence

from steamcall_tf2_identity.enums import KILLSTREAK_TIER_NAMES
from steamcall_tf2_identity.model.item import RecipeInput, SpellRef, _recipe_input_sort_key
from steamcall_tf2_identity.providers.base import SchemaProvider

KILLSTREAK_NAMES_TO_TIERS = {value: key for key, value in KILLSTREAK_TIER_NAMES.items()}


def parse_amount(value: object) -> int:
    if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 10:
        return int(value)
    if type(value) is int:
        return value
    raise ValueError("Invalid amount")


def parse_flag(value: object) -> bool:
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    raise ValueError("Expected boolean or integer zero or one")


def resolve_spell_names(names: Iterable[str], schema: SchemaProvider) -> tuple[SpellRef, ...]:
    result: list[SpellRef] = []
    for name in names:
        spell = schema.get_spell_by_name(name)
        if spell is not None:
            result.append(spell)
    return tuple(result)


def resolve_input_defindex(name: str, schema: SchemaProvider) -> int | None:
    direct = schema.get_defindex_by_name(name)
    if direct is not None:
        return direct
    if name.startswith("The "):
        return schema.get_defindex_by_name(name[4:])
    return None


def parse_recipe_inputs(
    inputs: Sequence[dict[str, object]],
    schema: SchemaProvider,
) -> tuple[RecipeInput, ...]:
    result: list[RecipeInput] = []
    for raw_input in inputs:
        name = str(raw_input["name"])
        count = raw_input.get("quantity", 1)
        if isinstance(count, bool) or not isinstance(count, (str, int)):
            raise ValueError("Invalid ingredient count")
        quantity = int(count)
        quality_name = "Unique"
        if name.startswith("Unique "):
            name = name[7:]
        if name.startswith("Strange "):
            name = name[8:]
            quality_name = "Strange"
        quality = schema.get_quality_by_name(quality_name) or 6
        killstreak_tier = None
        defindex = None
        if name.endswith(" Killstreak Item"):
            prefix = name[: -len(" Item")]
            killstreak_tier = KILLSTREAK_NAMES_TO_TIERS.get(prefix)
        else:
            defindex = resolve_input_defindex(name, schema)
        result.append(
            RecipeInput(
                defindex=defindex,
                quality=quality,
                quantity=quantity,
                killstreak_tier=killstreak_tier,
            )
        )
    return tuple(sorted(result, key=_recipe_input_sort_key))
