from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from steamcall_tf2_identity.model.item import SpellRef
from steamcall_tf2_identity.providers.base import ItemsGameAttribute, ItemsGameItem, SchemaItem
from steamcall_tf2_identity.providers.memory import MemorySchemaProvider

SNAPSHOT_VERSION = 1


def _schema_item_to_dict(item: SchemaItem) -> dict[str, Any]:
    return {
        "defindex": item.defindex,
        "item_name": item.item_name,
        "proper_name": item.proper_name,
        "item_quality": item.item_quality,
    }


def _schema_item_from_dict(raw: dict[str, Any]) -> SchemaItem:
    return SchemaItem(
        defindex=int(raw["defindex"]),
        item_name=str(raw["item_name"]),
        proper_name=bool(raw.get("proper_name", False)),
        item_quality=int(raw.get("item_quality", 6)),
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
    }


def _items_game_item_from_dict(raw: dict[str, Any]) -> ItemsGameItem:
    attributes = raw.get("attributes")
    parsed_attributes = None
    if isinstance(attributes, dict):
        parsed_attributes = {
            str(key): ItemsGameAttribute(
                attribute_class=str(value.get("attribute_class", "")),
                value=str(value.get("value", "")),
            )
            for key, value in attributes.items()
            if isinstance(value, dict)
        }
    return ItemsGameItem(
        name=str(raw.get("name", "")),
        capabilities=(
            {str(key): str(value) for key, value in raw.get("capabilities", {}).items()}
            if isinstance(raw.get("capabilities"), dict)
            else None
        ),
        static_attrs=(
            {str(key): str(value) for key, value in raw.get("static_attrs", {}).items()}
            if isinstance(raw.get("static_attrs"), dict)
            else None
        ),
        attributes=parsed_attributes,
    )


def _spell_to_dict(spell: SpellRef) -> dict[str, int]:
    return {
        "defindex": spell.defindex,
        "value": spell.value,
    }


def _spell_from_dict(raw: dict[str, Any]) -> SpellRef:
    return SpellRef(defindex=int(raw["defindex"]), value=int(raw["value"]))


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
    version = snapshot.get("version")
    if (
        isinstance(version, bool)
        or not isinstance(version, (int, str))
        or int(version) != SNAPSHOT_VERSION
    ):
        raise ValueError(f"Unsupported memory provider snapshot version: {version!r}")

    provider = MemorySchemaProvider(
        schema_items={
            int(defindex): _schema_item_from_dict(value)
            for defindex, value in snapshot.get("schema_items", {}).items()
        },
        items_game_items={
            int(defindex): _items_game_item_from_dict(value)
            for defindex, value in snapshot.get("items_game_items", {}).items()
        },
        defindexes_by_name={
            str(key): int(value) for key, value in snapshot.get("defindexes_by_name", {}).items()
        },
        qualities_by_name={
            str(key): int(value) for key, value in snapshot.get("qualities_by_name", {}).items()
        },
        qualities_by_id={
            int(key): str(value) for key, value in snapshot.get("qualities_by_id", {}).items()
        },
        effects_by_name={
            str(key): int(value) for key, value in snapshot.get("effects_by_name", {}).items()
        },
        effects_by_id={
            int(key): str(value) for key, value in snapshot.get("effects_by_id", {}).items()
        },
        paintkits_by_name={
            str(key): int(value) for key, value in snapshot.get("paintkits_by_name", {}).items()
        },
        paintkits_by_id={
            int(key): str(value) for key, value in snapshot.get("paintkits_by_id", {}).items()
        },
        spells_by_name={
            str(key): _spell_from_dict(value)
            for key, value in snapshot.get("spells_by_name", {}).items()
        },
        spell_names_by_id={
            (int(value["defindex"]), int(value["value"])): str(value["name"])
            for value in snapshot.get("spell_names_by_id", [])
        },
        strange_parts_by_score_type={
            str(key): int(value)
            for key, value in snapshot.get("strange_parts_by_score_type", {}).items()
        },
        strange_parts_by_id={
            int(key): int(value) for key, value in snapshot.get("strange_parts_by_id", {}).items()
        },
        strange_part_names_by_id={
            int(key): str(value)
            for key, value in snapshot.get("strange_part_names_by_id", {}).items()
        },
        sheens_by_name={
            str(key): int(value) for key, value in snapshot.get("sheens_by_name", {}).items()
        },
        sheens_by_id={
            int(key): str(value) for key, value in snapshot.get("sheens_by_id", {}).items()
        },
        killstreakers_by_name={
            str(key): int(value) for key, value in snapshot.get("killstreakers_by_name", {}).items()
        },
        killstreakers_by_id={
            int(key): str(value) for key, value in snapshot.get("killstreakers_by_id", {}).items()
        },
        paints_by_name={
            str(key): int(value) for key, value in snapshot.get("paints_by_name", {}).items()
        },
        paints_by_id={
            int(key): str(value) for key, value in snapshot.get("paints_by_id", {}).items()
        },
        paints_by_color={
            str(key): int(value) for key, value in snapshot.get("paints_by_color", {}).items()
        },
    )
    schema_time = snapshot.get("schema_time")
    return provider, int(schema_time) if schema_time is not None else None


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
    payload = json.loads(Path(source).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Memory provider snapshot must decode to an object")
    return load_memory_provider_from_snapshot(payload)
