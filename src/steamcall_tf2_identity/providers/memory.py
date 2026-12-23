from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from steamcall_tf2_identity._validation import parse_amount
from steamcall_tf2_identity.enums import QUALITY_IDS_BY_NAME, QUALITY_NAMES
from steamcall_tf2_identity.errors import SchemaLookupError
from steamcall_tf2_identity.model.item import SpellRef
from steamcall_tf2_identity.providers.base import ItemsGameItem, NullSchemaProvider, SchemaItem


def _normalize_name(name: str) -> str:
    return " ".join(name.strip().lower().split())


def _normalize_mapping[V](mapping: dict[str, V]) -> dict[str, V]:
    result: dict[str, V] = {}
    for name, value in mapping.items():
        normalized = _normalize_name(name)
        if not normalized or (normalized in result and result[normalized] != value):
            raise SchemaLookupError("Empty name or conflicting normalized schema aliases")
        result[normalized] = value
    return result


@dataclass(slots=True)
class MemorySchemaProvider(NullSchemaProvider):
    _ambiguous_names: frozenset[str] = field(init=False, repr=False)
    _crate_definitions: dict[tuple[str, int], set[int]] = field(init=False, repr=False)
    _fixed_paintkits: dict[tuple[str, str], set[tuple[int, int]]] = field(init=False, repr=False)
    _paintkit_bases: dict[str, set[int]] = field(init=False, repr=False)
    _war_paints: dict[str, set[int]] = field(init=False, repr=False)
    items_game_items: dict[int, ItemsGameItem] = field(default_factory=dict)
    defindexes_by_name: dict[str, int] = field(default_factory=dict)
    qualities_by_name: dict[str, int] = field(default_factory=dict)
    qualities_by_id: dict[int, str] = field(default_factory=dict)
    effects_by_name: dict[str, int] = field(default_factory=dict)
    effects_by_id: dict[int, str] = field(default_factory=dict)
    paintkits_by_name: dict[str, int] = field(default_factory=dict)
    paintkits_by_id: dict[int, str] = field(default_factory=dict)
    spells_by_name: dict[str, SpellRef] = field(default_factory=dict)
    spell_names_by_id: dict[tuple[int, int], str] = field(default_factory=dict)
    strange_parts_by_score_type: dict[str, int] = field(default_factory=dict)
    strange_parts_by_id: dict[int, int] = field(default_factory=dict)
    strange_part_names_by_id: dict[int, str] = field(default_factory=dict)
    sheens_by_name: dict[str, int] = field(default_factory=dict)
    sheens_by_id: dict[int, str] = field(default_factory=dict)
    killstreakers_by_name: dict[str, int] = field(default_factory=dict)
    killstreakers_by_id: dict[int, str] = field(default_factory=dict)
    paints_by_name: dict[str, int] = field(default_factory=dict)
    paints_by_id: dict[int, str] = field(default_factory=dict)
    paints_by_color: dict[str, int] = field(default_factory=dict)
    market_defindexes_by_name: dict[str, int] = field(default_factory=dict)
    australium_defindexes_by_name: dict[str, int] = field(default_factory=dict)
    recipe_outputs_by_target: dict[int, dict[int, int]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.qualities_by_name:
            self.qualities_by_name = QUALITY_IDS_BY_NAME.copy()
        if not self.qualities_by_id:
            self.qualities_by_id = {int(key): value for key, value in QUALITY_NAMES.items()}
        names: dict[str, int] = {}
        ambiguous: set[str] = set()
        for definition, item in self.schema_items.items():
            if definition != item.defindex:
                raise SchemaLookupError("Schema item key and definition disagree")
            name = _normalize_name(item.item_name)
            if name in names and names[name] != definition:
                ambiguous.add(name)
            names[name] = definition
        self._ambiguous_names = frozenset(ambiguous)
        self.defindexes_by_name = {
            name: definition for name, definition in names.items() if name and name not in ambiguous
        } | _normalize_mapping(self.defindexes_by_name)
        self.qualities_by_name = _normalize_mapping(self.qualities_by_name)
        self.effects_by_name = _normalize_mapping(self.effects_by_name)
        self.paintkits_by_name = _normalize_mapping(self.paintkits_by_name)
        self.spells_by_name = _normalize_mapping(self.spells_by_name)
        self.strange_parts_by_score_type = _normalize_mapping(self.strange_parts_by_score_type)
        self.sheens_by_name = _normalize_mapping(self.sheens_by_name)
        self.killstreakers_by_name = _normalize_mapping(self.killstreakers_by_name)
        self.paints_by_name = _normalize_mapping(self.paints_by_name)
        self.paints_by_color = _normalize_mapping(self.paints_by_color)
        self.market_defindexes_by_name = _normalize_mapping(self.market_defindexes_by_name)
        self.australium_defindexes_by_name = _normalize_mapping(self.australium_defindexes_by_name)
        for recipe, targets in self.recipe_outputs_by_target.items():
            for target, output in targets.items():
                if not all(
                    definition in self.schema_items for definition in (recipe, target, output)
                ):
                    raise SchemaLookupError("Unknown definition in recipe output mapping")
        self._crate_definitions = defaultdict(set)
        for definition, game_item in self.items_game_items.items():
            crate = self.schema_items.get(definition)
            if crate is None:
                continue
            name = _normalize_name(crate.item_name)
            series = (game_item.static_attrs or {}).get("set supply crate series")
            if (
                name in self._ambiguous_names
                and name not in self.defindexes_by_name
                and series is not None
            ):
                key = name, parse_amount(series, field="schema crate series")
                self._crate_definitions[key].add(definition)
        self._index_paintkits()

    def get_recipe_output_definition(self, recipe: int, target: int) -> int | None:
        """Return a catalog-confirmed output for the specific recipe and target."""
        targets = self.recipe_outputs_by_target.get(recipe)
        return targets.get(target) if targets is not None else None

    def get_crate_definition(self, name: str, series: int) -> int | None:
        """Use a catalog series to disambiguate definitions with the same item name."""
        normalized = _normalize_name(name)
        candidates = self._crate_definitions.get((normalized, series))
        if candidates is None and normalized.startswith("the "):
            candidates = self._crate_definitions.get((normalized[4:], series))
        if not candidates:
            return None
        if len(candidates) > 1:
            raise SchemaLookupError("Ambiguous crate series in schema")
        return next(iter(candidates))

    def _index_paintkits(self) -> None:
        self._fixed_paintkits = defaultdict(set)
        self._paintkit_bases = defaultdict(set)
        self._war_paints = defaultdict(set)
        for definition, game_item in self.items_game_items.items():
            item = self.schema_items.get(definition)
            if item is None:
                continue
            name = _normalize_name(item.item_name)
            static = game_item.static_attrs or {}
            if "paintkit_proto_def_index" in static:
                kit = parse_amount(static["paintkit_proto_def_index"], field="schema paint kit")
                label = self.paintkits_by_id.get(kit)
                if label:
                    paint = _normalize_name(label)
                    self._fixed_paintkits[name, paint].add((definition, kit))
                    if "paintkit_tool" in game_item.prefabs:
                        self._war_paints[paint].add(kit)
            elif "paintkit_base" in game_item.prefabs and "paintkit_tool" not in game_item.prefabs:
                self._paintkit_bases[name].add(definition)

    def _decorated_candidates(self, paint: str, item_name: str) -> set[tuple[int, int]]:
        paint, name = _normalize_name(paint), _normalize_name(item_name)
        attached = self._fixed_paintkits.get((name, paint), set())
        applied = {
            (definition, kit)
            for definition in self._paintkit_bases.get(name, ())
            for kit in self._war_paints.get(paint, ())
        }
        return attached | applied

    def get_decorated_definition(self, paint: str, item_name: str) -> tuple[int, int] | None:
        """Resolve a unique (definition, paint kit) from catalog paint kit evidence."""
        candidates = self._decorated_candidates(paint, item_name)
        if len(candidates) > 1:
            raise SchemaLookupError("Ambiguous decorated item in schema")
        return next(iter(candidates), None)

    def get_decorated_definition_with_hint(
        self, paint: str, item_name: str, definition: int
    ) -> int | None:
        candidates = {
            kit
            for candidate, kit in self._decorated_candidates(paint, item_name)
            if candidate == definition
        }
        if len(candidates) > 1:
            raise SchemaLookupError("Ambiguous paint kit for confirmed definition")
        return next(iter(candidates), None)

    def get_market_defindex_by_name(self, name: str) -> int | None:
        return self.market_defindexes_by_name.get(_normalize_name(name))

    def get_australium_defindex_by_name(self, name: str) -> int | None:
        return self.australium_defindexes_by_name.get(_normalize_name(name))

    def get_schema_item_by_defindex(self, defindex: int) -> SchemaItem | None:
        return self.schema_items.get(defindex)

    def get_items_game_item_by_defindex(self, defindex: int) -> ItemsGameItem | None:
        return self.items_game_items.get(defindex)

    def get_defindex_by_name(self, name: str) -> int | None:
        normalized = _normalize_name(name)
        direct = self.defindexes_by_name.get(normalized)
        if direct is not None:
            return direct
        if normalized in self._ambiguous_names:
            raise SchemaLookupError("Ambiguous item name requires an explicit schema alias")
        if normalized.startswith("the "):
            bare = normalized[4:]
            if bare in self._ambiguous_names and bare not in self.defindexes_by_name:
                raise SchemaLookupError("Ambiguous item name requires an explicit schema alias")
            return self.defindexes_by_name.get(bare)
        return None

    def get_quality_by_name(self, name: str) -> int | None:
        return self.qualities_by_name.get(_normalize_name(name))

    def get_quality_by_id(self, quality_id: int) -> str | None:
        return self.qualities_by_id.get(quality_id)

    def get_effect_by_name(self, name: str) -> int | None:
        return self.effects_by_name.get(_normalize_name(name))

    def get_effect_by_id(self, effect_id: int) -> str | None:
        return self.effects_by_id.get(effect_id)

    def get_paintkit_by_name(self, name: str) -> int | None:
        return self.paintkits_by_name.get(_normalize_name(name))

    def get_paintkit_by_id(self, paintkit_id: int) -> str | None:
        return self.paintkits_by_id.get(paintkit_id)

    def get_spell_by_name(self, name: str) -> SpellRef | None:
        return self.spells_by_name.get(_normalize_name(name))

    def get_spell_name(self, spell: SpellRef) -> str | None:
        return self.spell_names_by_id.get((spell.defindex, spell.value))

    def get_strange_part_by_score_type(self, score_type: str) -> int | None:
        return self.strange_parts_by_score_type.get(_normalize_name(score_type))

    def get_strange_part_by_id(self, part_id: int) -> int | None:
        return self.strange_parts_by_id.get(part_id)

    def get_strange_part_name_by_id(self, part_id: int) -> str | None:
        return self.strange_part_names_by_id.get(part_id)

    def get_sheen_by_name(self, name: str) -> int | None:
        return self.sheens_by_name.get(_normalize_name(name))

    def get_sheen_by_id(self, sheen_id: int) -> str | None:
        return self.sheens_by_id.get(sheen_id)

    def get_killstreaker_by_name(self, name: str) -> int | None:
        return self.killstreakers_by_name.get(_normalize_name(name))

    def get_killstreaker_by_id(self, killstreaker_id: int) -> str | None:
        return self.killstreakers_by_id.get(killstreaker_id)

    def get_paint_by_name(self, name: str) -> int | None:
        return self.paints_by_name.get(_normalize_name(name))

    def get_paint_by_id(self, paint_id: int) -> str | None:
        return self.paints_by_id.get(paint_id)

    def get_paint_by_color(self, color: str) -> int | None:
        return self.paints_by_color.get(color.lower())
