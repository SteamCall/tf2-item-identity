from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from steamcall_tf2_identity.model.item import SpellRef


@dataclass(frozen=True, slots=True)
class ItemsGameAttribute:
    attribute_class: str
    value: str


@dataclass(frozen=True, slots=True)
class ItemsGameItem:
    name: str
    capabilities: dict[str, str] | None = None
    static_attrs: dict[str, str] | None = None
    attributes: dict[str, ItemsGameAttribute] | None = None
    prefabs: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class SchemaItem:
    defindex: int
    item_name: str
    proper_name: bool = False
    item_quality: int = 6
    builtin_strange_scores: tuple[str, ...] | None = None

    def __post_init__(self) -> None:
        scores = self.builtin_strange_scores
        if scores is not None and (
            not isinstance(scores, tuple)
            or any(not isinstance(score, str) or not score.strip() for score in scores)
        ):
            raise ValueError("Expected a tuple of built-in Strange score labels")


class SchemaProvider(Protocol):
    def get_schema_item_by_defindex(self, defindex: int) -> SchemaItem | None: ...
    def get_items_game_item_by_defindex(self, defindex: int) -> ItemsGameItem | None: ...
    def get_defindex_by_name(self, name: str) -> int | None: ...
    def get_quality_by_name(self, name: str) -> int | None: ...
    def get_quality_by_id(self, quality_id: int) -> str | None: ...
    def get_effect_by_name(self, name: str) -> int | None: ...
    def get_effect_by_id(self, effect_id: int) -> str | None: ...
    def get_paintkit_by_name(self, name: str) -> int | None: ...
    def get_paintkit_by_id(self, paintkit_id: int) -> str | None: ...
    def get_spell_by_name(self, name: str) -> SpellRef | None: ...
    def get_spell_name(self, spell: SpellRef) -> str | None: ...
    def get_strange_part_by_score_type(self, score_type: str) -> int | None: ...
    def get_strange_part_by_id(self, part_id: int) -> int | None: ...
    def get_strange_part_name_by_id(self, part_id: int) -> str | None: ...
    def get_sheen_by_name(self, name: str) -> int | None: ...
    def get_sheen_by_id(self, sheen_id: int) -> str | None: ...
    def get_killstreaker_by_name(self, name: str) -> int | None: ...
    def get_killstreaker_by_id(self, killstreaker_id: int) -> str | None: ...
    def get_paint_by_name(self, name: str) -> int | None: ...
    def get_paint_by_id(self, paint_id: int) -> str | None: ...
    def get_paint_by_color(self, color: str) -> int | None: ...


@dataclass(slots=True)
class NullSchemaProvider:
    schema_items: dict[int, SchemaItem] = field(default_factory=dict)

    def get_schema_item_by_defindex(self, defindex: int) -> SchemaItem | None:
        return self.schema_items.get(defindex)

    def get_items_game_item_by_defindex(self, defindex: int) -> ItemsGameItem | None:
        return None

    def get_defindex_by_name(self, name: str) -> int | None:
        return None

    def get_quality_by_name(self, name: str) -> int | None:
        return None

    def get_quality_by_id(self, quality_id: int) -> str | None:
        return None

    def get_effect_by_name(self, name: str) -> int | None:
        return None

    def get_effect_by_id(self, effect_id: int) -> str | None:
        return None

    def get_paintkit_by_name(self, name: str) -> int | None:
        return None

    def get_paintkit_by_id(self, paintkit_id: int) -> str | None:
        return None

    def get_spell_by_name(self, name: str) -> SpellRef | None:
        return None

    def get_spell_name(self, spell: SpellRef) -> str | None:
        return None

    def get_strange_part_by_score_type(self, score_type: str) -> int | None:
        return None

    def get_strange_part_by_id(self, part_id: int) -> int | None:
        return None

    def get_strange_part_name_by_id(self, part_id: int) -> str | None:
        return None

    def get_sheen_by_name(self, name: str) -> int | None:
        return None

    def get_sheen_by_id(self, sheen_id: int) -> str | None:
        return None

    def get_killstreaker_by_name(self, name: str) -> int | None:
        return None

    def get_killstreaker_by_id(self, killstreaker_id: int) -> str | None:
        return None

    def get_paint_by_name(self, name: str) -> int | None:
        return None

    def get_paint_by_id(self, paint_id: int) -> str | None:
        return None

    def get_paint_by_color(self, color: str) -> int | None:
        return None
