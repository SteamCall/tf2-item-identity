from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from steamcall_tf2_identity._validation import parse_amount, parse_flag
from steamcall_tf2_identity.errors import ParseError
from steamcall_tf2_identity.model.item import SpellRef
from steamcall_tf2_identity.providers.base import ItemsGameAttribute, ItemsGameItem, SchemaItem
from steamcall_tf2_identity.providers.memory import MemorySchemaProvider

SNAPSHOT_VERSION = 1
_MAX_SNAPSHOT_BYTES = 64 * 1024 * 1024


def _object(raw: object) -> dict[str, Any]:
    if not isinstance(raw, dict) or any(not isinstance(key, str) for key in raw):
        raise ParseError("Expected a schema object with string keys")
    return raw


def _text(raw: object) -> str:
    if not isinstance(raw, str):
        raise ParseError("Expected schema text")
    return raw


def _map[K, V](
    raw: object,
    key_type: Callable[[object], K],
    value_type: Callable[[Any], V],
) -> dict[K, V]:
    result: dict[K, V] = {}
    for key, value in _object(raw).items():
        converted = key_type(key)
        if converted in result:
            raise ParseError("Repeated schema dictionary key")
        result[converted] = value_type(value)
    return result


def _schema_item_to_dict(item: SchemaItem) -> dict[str, Any]:
    result: dict[str, Any] = {
        "defindex": item.defindex,
        "item_name": item.item_name,
        "proper_name": item.proper_name,
        "item_quality": item.item_quality,
    }
    if item.builtin_strange_scores is not None:
        result["builtin_strange_scores"] = list(item.builtin_strange_scores)
    return result


def _schema_item_from_dict(raw: dict[str, Any]) -> SchemaItem:
    raw = _object(raw)
    scores = raw.get("builtin_strange_scores")
    if scores is not None and not isinstance(scores, list):
        raise ParseError("Expected a list of built-in Strange score labels")
    return SchemaItem(
        defindex=parse_amount(raw.get("defindex"), field="schema definition"),
        item_name=_text(raw.get("item_name")),
        proper_name=parse_flag(raw.get("proper_name", False)),
        item_quality=parse_amount(raw.get("item_quality", 6), field="schema quality"),
        builtin_strange_scores=None if scores is None else tuple(_text(s) for s in scores),
    )


def _items_game_item_to_dict(item: ItemsGameItem) -> dict[str, Any]:
    attributes = None
    if item.attributes:
        attributes = {
            key: {
                "attribute_class": value.attribute_class,
                "value": value.value,
            }
            for key, value in sorted(item.attributes.items())
        }
    return {
        "name": item.name,
        "capabilities": item.capabilities,
        "static_attrs": item.static_attrs,
        "attributes": attributes,
        "prefabs": list(item.prefabs),
    }


def _items_game_item_from_dict(raw: dict[str, Any]) -> ItemsGameItem:
    raw = _object(raw)

    def attribute(value: object) -> ItemsGameAttribute:
        entry = _object(value)
        return ItemsGameAttribute(
            attribute_class=_text(entry.get("attribute_class", "")),
            value=_text(entry.get("value", "")),
        )

    def optional_map[V](key: str, convert: Callable[[Any], V]) -> dict[str, V] | None:
        value = raw.get(key)
        return None if value is None else _map(value, _text, convert)

    prefabs = raw.get("prefabs", [])
    if not isinstance(prefabs, list):
        raise ParseError("Expected schema prefab list")
    return ItemsGameItem(
        name=_text(raw.get("name", "")),
        capabilities=optional_map("capabilities", _text),
        static_attrs=optional_map("static_attrs", _text),
        attributes=optional_map("attributes", attribute),
        prefabs=tuple(_text(value) for value in prefabs),
    )


def _spell_to_dict(spell: SpellRef) -> dict[str, int]:
    return {
        "defindex": spell.defindex,
        "value": spell.value,
    }


def _spell_from_dict(raw: dict[str, Any]) -> SpellRef:
    raw = _object(raw)
    return SpellRef(
        defindex=parse_amount(raw.get("defindex")), value=parse_amount(raw.get("value"))
    )


def build_memory_provider_snapshot(
    provider: MemorySchemaProvider,
    *,
    schema_time: int | None = None,
) -> dict[str, Any]:
    return {
        "version": SNAPSHOT_VERSION,
        "schema_time": schema_time,
        "schema_items": {
            str(defindex): _schema_item_to_dict(item)
            for defindex, item in sorted(provider.schema_items.items())
        },
        "items_game_items": {
            str(defindex): _items_game_item_to_dict(item)
            for defindex, item in sorted(provider.items_game_items.items())
        },
        "defindexes_by_name": dict(sorted(provider.defindexes_by_name.items())),
        "market_defindexes_by_name": dict(sorted(provider.market_defindexes_by_name.items())),
        "australium_defindexes_by_name": dict(
            sorted(provider.australium_defindexes_by_name.items())
        ),
        "recipe_outputs_by_target": {
            str(recipe): {str(target): output for target, output in sorted(targets.items())}
            for recipe, targets in sorted(provider.recipe_outputs_by_target.items())
        },
        "qualities_by_name": dict(sorted(provider.qualities_by_name.items())),
        "qualities_by_id": {
            str(key): value for key, value in sorted(provider.qualities_by_id.items())
        },
        "effects_by_name": dict(sorted(provider.effects_by_name.items())),
        "effects_by_id": {str(key): value for key, value in sorted(provider.effects_by_id.items())},
        "paintkits_by_name": dict(sorted(provider.paintkits_by_name.items())),
        "paintkits_by_id": {
            str(key): value for key, value in sorted(provider.paintkits_by_id.items())
        },
        "spells_by_name": {
            key: _spell_to_dict(value) for key, value in sorted(provider.spells_by_name.items())
        },
        "spell_names_by_id": [
            {"defindex": defindex, "value": value, "name": name}
            for (defindex, value), name in sorted(provider.spell_names_by_id.items())
        ],
        "strange_parts_by_score_type": dict(sorted(provider.strange_parts_by_score_type.items())),
        "strange_parts_by_id": {
            str(key): value for key, value in sorted(provider.strange_parts_by_id.items())
        },
        "strange_part_names_by_id": {
            str(key): value for key, value in sorted(provider.strange_part_names_by_id.items())
        },
        "sheens_by_name": dict(sorted(provider.sheens_by_name.items())),
        "sheens_by_id": {str(key): value for key, value in sorted(provider.sheens_by_id.items())},
        "killstreakers_by_name": dict(sorted(provider.killstreakers_by_name.items())),
        "killstreakers_by_id": {
            str(key): value for key, value in sorted(provider.killstreakers_by_id.items())
        },
        "paints_by_name": dict(sorted(provider.paints_by_name.items())),
        "paints_by_id": {str(key): value for key, value in sorted(provider.paints_by_id.items())},
        "paints_by_color": dict(sorted(provider.paints_by_color.items())),
    }


def load_memory_provider_from_snapshot(
    snapshot: dict[str, Any],
) -> tuple[MemorySchemaProvider, int | None]:
    snapshot = _object(snapshot)
    if parse_amount(snapshot.get("version"), field="snapshot version") != SNAPSHOT_VERSION:
        raise ParseError("Unsupported memory provider snapshot version")
    spell_names: dict[tuple[int, int], str] = {}
    raw_spell_names = snapshot.get("spell_names_by_id", [])
    if not isinstance(raw_spell_names, list):
        raise ParseError("Expected spell names list")
    for value in raw_spell_names:
        entry = _object(value)
        spell = _spell_from_dict(entry)
        key = (spell.defindex, spell.value)
        if key in spell_names:
            raise ParseError("Repeated schema spell")
        spell_names[key] = _text(entry.get("name"))

    provider = MemorySchemaProvider(
        schema_items=_map(snapshot.get("schema_items", {}), parse_amount, _schema_item_from_dict),
        items_game_items=_map(
            snapshot.get("items_game_items", {}), parse_amount, _items_game_item_from_dict
        ),
        defindexes_by_name=_map(snapshot.get("defindexes_by_name", {}), _text, parse_amount),
        market_defindexes_by_name=_map(
            snapshot.get("market_defindexes_by_name", {}), _text, parse_amount
        ),
        australium_defindexes_by_name=_map(
            snapshot.get("australium_defindexes_by_name", {}), _text, parse_amount
        ),
        recipe_outputs_by_target=_map(
            snapshot.get("recipe_outputs_by_target", {}),
            parse_amount,
            lambda targets: _map(targets, parse_amount, parse_amount),
        ),
        qualities_by_name=_map(snapshot.get("qualities_by_name", {}), _text, parse_amount),
        qualities_by_id=_map(snapshot.get("qualities_by_id", {}), parse_amount, _text),
        effects_by_name=_map(snapshot.get("effects_by_name", {}), _text, parse_amount),
        effects_by_id=_map(snapshot.get("effects_by_id", {}), parse_amount, _text),
        paintkits_by_name=_map(snapshot.get("paintkits_by_name", {}), _text, parse_amount),
        paintkits_by_id=_map(snapshot.get("paintkits_by_id", {}), parse_amount, _text),
        sheens_by_name=_map(snapshot.get("sheens_by_name", {}), _text, parse_amount),
        sheens_by_id=_map(snapshot.get("sheens_by_id", {}), parse_amount, _text),
        killstreakers_by_name=_map(snapshot.get("killstreakers_by_name", {}), _text, parse_amount),
        killstreakers_by_id=_map(snapshot.get("killstreakers_by_id", {}), parse_amount, _text),
        paints_by_name=_map(snapshot.get("paints_by_name", {}), _text, parse_amount),
        paints_by_id=_map(snapshot.get("paints_by_id", {}), parse_amount, _text),
        spells_by_name=_map(snapshot.get("spells_by_name", {}), _text, _spell_from_dict),
        strange_parts_by_score_type=_map(
            snapshot.get("strange_parts_by_score_type", {}), _text, parse_amount
        ),
        strange_parts_by_id=_map(
            snapshot.get("strange_parts_by_id", {}), parse_amount, parse_amount
        ),
        strange_part_names_by_id=_map(
            snapshot.get("strange_part_names_by_id", {}), parse_amount, _text
        ),
        paints_by_color=_map(snapshot.get("paints_by_color", {}), _text, parse_amount),
        spell_names_by_id=spell_names,
    )
    schema_time = snapshot.get("schema_time")
    return provider, parse_amount(
        schema_time, field="schema time"
    ) if schema_time is not None else None


def dump_memory_provider_snapshot(
    provider: MemorySchemaProvider,
    destination: str | Path,
    *,
    schema_time: int | None = None,
) -> Path:
    path = Path(destination)
    payload = build_memory_provider_snapshot(provider, schema_time=schema_time)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def load_memory_provider_snapshot_file(
    source: str | Path,
) -> tuple[MemorySchemaProvider, int | None]:
    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ParseError("Repeated snapshot JSON key")
        return result

    def reject_constant(_: str) -> None:
        raise ParseError("Non-finite snapshot number")

    with Path(source).open("rb") as stream:
        data = stream.read(_MAX_SNAPSHOT_BYTES + 1)
    if len(data) > _MAX_SNAPSHOT_BYTES:
        raise ParseError("Schema snapshot exceeds the size limit")
    try:
        payload = json.loads(
            data.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=reject_constant
        )
    except ParseError:
        raise
    except (ValueError, RecursionError):
        raise ParseError("Invalid snapshot JSON") from None
    return load_memory_provider_from_snapshot(_object(payload))
