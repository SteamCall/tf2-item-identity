from __future__ import annotations

from collections.abc import Iterable, Sequence

from steamcall_tf2_identity._validation import parse_amount as parse_amount
from steamcall_tf2_identity._validation import parse_flag as parse_flag
from steamcall_tf2_identity.enums import KILLSTREAK_TIER_NAMES
from steamcall_tf2_identity.errors import ParseError, SchemaLookupError
from steamcall_tf2_identity.model.item import RecipeInput, SpellRef, _recipe_input_sort_key
from steamcall_tf2_identity.providers.base import ItemsGameItem, SchemaProvider

KILLSTREAK_NAMES_TO_TIERS = {value: key for key, value in KILLSTREAK_TIER_NAMES.items()}


def require_schema_id(value: int | None, trait: str) -> int:
    if value is None:
        raise SchemaLookupError(f"No schema mapping for observed {trait}")
    return value


def get_static_crate_series(item: ItemsGameItem | None) -> int | None:
    value = item.static_attrs.get("set supply crate series") if item and item.static_attrs else None
    return parse_amount(value, field="crate series") if value is not None else None


def resolve_spell_names(names: Iterable[str], schema: SchemaProvider) -> tuple[SpellRef, ...]:
    result: list[SpellRef] = []
    for name in names:
        spell = schema.get_spell_by_name(name)
        if spell is None:
            raise SchemaLookupError("No schema mapping for observed spell")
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
        name = raw_input.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ParseError("Missing or invalid recipe input name")
        quantity = parse_amount(raw_input.get("quantity", 1), field="ingredient count", minimum=1)
        quality_name = "Unique"
        if name.startswith("Unique "):
            name = name[7:]
        if name.startswith("Strange "):
            name = name[8:]
            quality_name = "Strange"
        quality = require_schema_id(schema.get_quality_by_name(quality_name), "ingredient quality")
        killstreak_tier = None
        defindex = None
        if name.endswith("Killstreak Item"):
            prefix = name[: -len(" Item")]
            killstreak_tier = require_schema_id(
                KILLSTREAK_NAMES_TO_TIERS.get(prefix), "ingredient killstreak tier"
            )
        else:
            defindex = require_schema_id(resolve_input_defindex(name, schema), "ingredient")
        result.append(
            RecipeInput(
                defindex=defindex,
                quality=quality,
                quantity=quantity,
                killstreak_tier=killstreak_tier,
            )
        )
    return tuple(sorted(result, key=_recipe_input_sort_key))
