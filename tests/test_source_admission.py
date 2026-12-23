import struct
from copy import deepcopy

import pytest

from steamcall_tf2_identity import (
    SKU,
    BptfParser,
    CompositeSchemaProvider,
    EconParser,
    ItemsGameItem,
    MemorySchemaProvider,
    NullSchemaProvider,
    ParseError,
    SchemaItem,
    SchemaLookupError,
    SteamInventoryParser,
    TF2APIParser,
    TF2GCParser,
    build_memory_provider_snapshot,
    dump_memory_provider_snapshot,
    load_memory_provider_from_snapshot,
    load_memory_provider_snapshot_file,
    parse_market_hash_name_result,
)

API_ITEM = {"id": 7, "defindex": 205, "quality": 6}
GC_ITEM = {"id": "7", "def_index": 205, "quality": 6, "origin": 0}


@pytest.mark.parametrize("value", [True, 1.5, " 1", "１", 4294967296, float("nan")])
def test_source_headers_do_not_truncate(value):
    schema = NullSchemaProvider()
    with pytest.raises(ParseError):
        BptfParser(schema).parse_item({"defindex": value, "quality": {"id": 6}})
    with pytest.raises(ParseError):
        TF2GCParser(schema).parse_item({**GC_ITEM, "def_index": value})
    with pytest.raises(ParseError):
        EconParser(schema).parse_item({"defindex": value})


@pytest.mark.parametrize(
    "value",
    [True, 23.9, float("inf"), float("nan"), b"\0" * 3, b"\0" * 5, {"type": "Buffer", "data": 4}],
)
def test_gc_values_need_the_right_type_and_width(value):
    with pytest.raises(ParseError):
        TF2GCParser(NullSchemaProvider()).parse_item(
            {**GC_ITEM, "attribute": [{"def_index": 134, "value": value}]}
        )


def test_api_keeps_integer_attributes_and_zero_evidence():
    item = TF2APIParser(NullSchemaProvider()).parse_item(
        {
            **API_ITEM,
            "attributes": [
                {"defindex": 834, "value": "4294967295", "float_value": 4294967296.0},
                {"defindex": 1004, "float_value": 0},
                {"defindex": 229, "float_value": 42.0},
            ],
        }
    )
    assert item.to_full_key() == "i1:205;6;pk4294967295@sp-1004.0;cn-42"


def test_gc_reads_craft_number_and_australium_as_binary_unsigned_integers():
    item = TF2GCParser(NullSchemaProvider()).parse_item(
        {
            **GC_ITEM,
            "attribute": [
                {"def_index": 229, "value_bytes": struct.pack("<I", 42)},
                {"def_index": 2027, "value_bytes": struct.pack("<I", 1)},
            ],
        }
    )
    assert item.core.australium
    assert item.extra.craft_number == 42


@pytest.mark.parametrize(
    ("fields", "craftable", "tradable"),
    [
        ({"flags": 2}, False, True),
        ({"flags": 8, "attribute": [{"def_index": 195, "value": 1}]}, False, False),
        ({"origin": 5}, False, True),
        ({"origin": 6}, True, True),
        ({"origin": 14}, False, False),
        ({"origin": 15}, True, True),
        ({"origin": 17}, False, False),
        ({"origin": 18}, False, False),
        ({"origin": 19}, True, True),
        ({"origin": 29}, True, False),
        ({"quality": 7}, False, False),
        ({"attribute": [{"def_index": 302, "value_bytes": struct.pack("<I", 0)}]}, True, True),
        ({"attribute": [{"def_index": 302, "value_bytes": struct.pack("<I", 1)}]}, False, False),
        ({"attribute": [{"def_index": 2051, "value": 1}]}, False, False),
    ],
)
def test_gc_reads_permanent_eligibility_evidence(fields, craftable, tradable):
    item = TF2GCParser(NullSchemaProvider()).parse_item({**GC_ITEM, **fields})
    assert (item.core.craftable, item.core.tradable) == (craftable, tradable)


def test_gc_distinguishes_loaner_attributes_from_shared_origin_value():
    parser = TF2GCParser(NullSchemaProvider())
    legacy = {**GC_ITEM, "origin": 24}
    assert parser.parse_item(legacy).to_full_key() == "i1:205;6"
    for attribute in (2051, 2052):
        temporary = {**legacy, "attribute": [{"def_index": attribute, "value": 1}]}
        assert parser.parse_item(temporary).to_full_key() == "i1:205;6;nc;nt"


def test_gc_purchased_items_require_crafting_flag_and_schema_capability():
    item = {**GC_ITEM, "origin": 2}
    schema = MemorySchemaProvider(
        items_game_items={
            205: ItemsGameItem("sample item", capabilities={"can_craft_if_purchased": "1"})
        }
    )
    capable = TF2GCParser(schema)
    assert not capable.parse_item(item).core.craftable
    assert capable.parse_item({**item, "flags": 16}).core.craftable
    assert not TF2GCParser(NullSchemaProvider()).parse_item({**item, "flags": 16}).core.craftable


def test_api_prefers_exact_craft_number_and_australium_flag():
    item = TF2APIParser(NullSchemaProvider()).parse_item(
        {
            **API_ITEM,
            "attributes": [
                {"defindex": 229, "value": "16777217", "float_value": 16777216.0},
                {"defindex": 2027, "value": "1", "float_value": 0.0},
            ],
        }
    )
    assert item.to_full_key() == "i1:205;6;a@cn-16777217"


def test_decimal_source_values_cannot_round_into_valid_attributes():
    parser = TF2APIParser(NullSchemaProvider())
    for defindex, value in ((134, "4.00000000000000001"), (2053, "0.99999999999999999")):
        with pytest.raises(ParseError):
            parser.parse_item({**API_ITEM, "attributes": [{"defindex": defindex, "value": value}]})
    item = parser.parse_item({**API_ITEM, "attributes": [{"defindex": 134, "value": "4e0"}]})
    assert item.core.effect_id == 4


def test_api_uses_static_crate_series_only_if_the_item_does_not_report_one():
    schema = MemorySchemaProvider(
        items_game_items={
            205: ItemsGameItem("sample case", static_attrs={"set supply crate series": "57"})
        }
    )
    parser = TF2APIParser(schema)
    assert parser.parse_item(API_ITEM).to_variant_key() == "i1:205;6;c57"
    assert (
        parser.parse_item(
            {**API_ITEM, "attributes": [{"defindex": 187, "value": 3}]}
        ).to_variant_key()
        == "i1:205;6;c3"
    )


def test_api_rejects_repeated_recipe_attribute_slots():
    parser = TF2APIParser(NullSchemaProvider())
    raw = {**API_ITEM, "attributes": [{"defindex": 2000, "itemdef": 12}]}
    other_slot = {"defindex": 2001, "itemdef": 12}
    assert (
        len(
            parser.parse_item(
                {**raw, "attributes": [*raw["attributes"], other_slot]}
            ).extra.recipe_inputs
        )
        == 2
    )
    with pytest.raises(ParseError, match="Repeated TF2 recipe attribute"):
        parser.parse_item(
            {**raw, "attributes": [*raw["attributes"], {"defindex": 2000, "itemdef": 13}]}
        )


def test_missing_numeric_value_and_conflicting_effects():
    parser = TF2APIParser(NullSchemaProvider())
    with pytest.raises(ParseError):
        parser.parse_item({**API_ITEM, "attributes": [{"defindex": 134}]})
    for pair in ((134, 2041), (2041, 134), (134, 134)):
        with pytest.raises(ParseError, match="effect|Repeated"):
            parser.parse_item(
                {
                    **API_ITEM,
                    "attributes": [
                        {"defindex": pair[0], "value": 2},
                        {"defindex": pair[1], "value": 3},
                    ],
                }
            )


def test_explicit_killstreak_tier_cannot_hide_conflicting_sheen():
    schema = NullSchemaProvider()
    attrs = [{"defindex": 2025, "value": 1}, {"defindex": 2014, "value": 2}]
    for ordering in (attrs, list(reversed(attrs))):
        with pytest.raises(ParseError, match="Conflicting killstreak"):
            TF2APIParser(schema).parse_item({**API_ITEM, "attributes": ordering})
    with pytest.raises(ParseError, match="Conflicting killstreak"):
        BptfParser(schema).parse_item(
            {"defindex": 205, "quality": {"id": 6}, "killstreakTier": 1, "sheen": {"id": 2}}
        )


def test_gc_recipe_progress_is_separate_from_required_count():
    parser = TF2GCParser(NullSchemaProvider())
    for fulfilled in (0, 1, 2):
        item = parser.parse_item(
            {
                **GC_ITEM,
                "attribute": [
                    {
                        "def_index": 2000,
                        "value_bytes": {
                            "type": "Buffer",
                            "data": [8, 18, 16, 6, 40, 2, 48, fulfilled],
                        },
                    }
                ],
            }
        )
        assert item.to_variant_key() == "i1:205;6@ri-18~6~2~x"


@pytest.mark.parametrize("value", [b"\x08\x01\x08\x02", b"\x00\x01", b"\x0a\x01\x01"])
def test_gc_recipe_rejects_repeated_fields_and_wrong_wire(value):
    with pytest.raises(ParseError):
        TF2GCParser._decode_recipe_component(value)


def test_repeated_parse_does_not_mutate_extracted_draft(sample_schema):
    parser = TF2GCParser(sample_schema)
    extracted, context = parser.extract(
        {**GC_ITEM, "attribute": [{"def_index": 380, "value_bytes": struct.pack("<f", 33)}]}
    )
    assert parser.parse(extracted, context) == parser.parse(extracted, context)
    assert extracted.draft.strange_parts == []


def test_schema_drift_cannot_turn_a_known_trait_into_absence():
    schema = MemorySchemaProvider()
    with pytest.raises(SchemaLookupError, match="spell"):
        BptfParser(schema).parse_item(
            {"defindex": 205, "quality": {"id": 6}, "spells": [{"name": "Unmapped example"}]}
        )
    with pytest.raises(SchemaLookupError, match="ingredient"):
        EconParser(schema).parse_item(
            {"defindex": 205, "descriptions": [{"value": "Input: 2 x Unmapped example"}]}
        )
    with pytest.raises(SchemaLookupError, match="paint"):
        TF2APIParser(schema).parse_item(
            {**API_ITEM, "attributes": [{"defindex": 142, "float_value": 123}]}
        )


def test_resolving_schema_names_does_not_choose_an_arbitrary_definition():
    items = {18: SchemaItem(18, "Example"), 205: SchemaItem(205, "EXAMPLE")}
    for definitions in (items, dict(reversed(list(items.items())))):
        with pytest.raises(SchemaLookupError):
            parse_market_hash_name_result("Example", MemorySchemaProvider(schema_items=definitions))
    schema = MemorySchemaProvider(schema_items=items, defindexes_by_name={"example": 205})
    assert parse_market_hash_name_result("Example", schema).item.to_full_key() == "i1:205;6"


def test_schema_protocol_supports_effects_and_decorated_names(sample_schema):
    schema = CompositeSchemaProvider([NullSchemaProvider(), sample_schema])
    assert parse_market_hash_name_result(
        "Isotope Frozen Aurora Rocket Launcher", schema
    ).item.to_full_key() == ("i1:18;15;u702;pk279")


def test_snapshot_roundtrip_and_strict_validation(sample_schema, tmp_path):
    valid = build_memory_provider_snapshot(sample_schema, schema_time=123)
    path = dump_memory_provider_snapshot(sample_schema, tmp_path / "schema.json", schema_time=123)
    schema, time = load_memory_provider_snapshot_file(path)
    assert build_memory_provider_snapshot(schema, schema_time=time) == valid
    for changes in (
        {"version": True},
        {"paints_by_name": {"Example": 1.1}},
        {"effects_by_id": {"1": "Example", "01": "Conflicting example"}},
        {"spell_names_by_id": "invalid"},
    ):
        with pytest.raises(ParseError):
            load_memory_provider_from_snapshot({**valid, **changes})
    malformed = deepcopy(valid)
    malformed["schema_items"]["18"]["proper_name"] = "false"
    with pytest.raises(ParseError):
        load_memory_provider_from_snapshot(malformed)
    path.write_text('{"version":1,"version":1}', encoding="utf-8")
    with pytest.raises(ParseError, match="Repeated"):
        load_memory_provider_snapshot_file(path)


def test_duplicate_steam_assets_fail_within_context_only():
    parser = SteamInventoryParser(NullSchemaProvider())
    asset = {"assetid": "7", "classid": "1", "instanceid": "0", "contextid": "2"}
    description = {"classid": "1", "instanceid": "0"}
    assert (
        len(
            parser.extract(
                {"assets": [asset, {**asset, "contextid": "3"}], "descriptions": [description]}
            )
        )
        == 2
    )
    with pytest.raises(ParseError, match="Repeated asset"):
        parser.extract({"assets": [asset, asset], "descriptions": [description]})


def test_non_crate_suffix_does_not_fabricate_series(sample_schema):
    with pytest.raises(ParseError, match="Unable to resolve"):
        parse_market_hash_name_result("Rocket Launcher #42", sample_schema)


def test_tool_schema_mapping_preserves_definition_zero(sample_schema):
    sample_schema.defindexes_by_name["strangifier"] = 0
    result = parse_market_hash_name_result("Rocket Launcher Strangifier", sample_schema)
    assert result.item.to_base_key() == "i1:0;6;td-18"


def test_sku_parse_diagnostics_do_not_repeat_unknown_payload_text():
    result = SKU.parse_result("205;6;opaque-extension", strict=False)
    assert result.item.to_full_key() == "i1:205;6"
    assert result.ignored_token_count == 1
    assert {"spells", "recipe_inputs", "elevated_quality"} <= set(result.unknown_traits)
    assert "opaque-extension" not in repr(result)
