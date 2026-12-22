import pytest

from steamcall_tf2_identity import (
    EconParser,
    MemorySchemaProvider,
    ParseError,
    SchemaItem,
    SteamInventoryParser,
    build_memory_provider_snapshot,
    load_memory_provider_from_snapshot,
)


@pytest.fixture
def catalog():
    return MemorySchemaProvider(
        schema_items={
            10: SchemaItem(10, "Sample Launcher", builtin_strange_scores=("Native Score",)),
            11: SchemaItem(11, "Sample Key", builtin_strange_scores=()),
            12: SchemaItem(12, "Sample Key"),
        },
        paintkits_by_name={"Sample Finish": 23},
        strange_parts_by_score_type={
            "Part Score": 6001,
            "Native Score": 6002,
            "Native Alias": 6002,
        },
        market_defindexes_by_name={"Sample Key": 11},
    )


def counter(value, **metadata):
    return {"value": value, "name": "attribute", "color": "756B5E"} | metadata


def test_steam_inventory_preserves_counter_origin_and_ignores_native_counts(catalog):
    parser = SteamInventoryParser(catalog)
    page = {
        "assets": [{"assetid": "sample", "classid": "1", "instanceid": "0"}],
        "descriptions": [
            {
                "classid": "1",
                "instanceid": "0",
                "defindex": 10,
                "descriptions": [
                    counter("(Native Score: 44)"),
                    counter("(Part Score: 0)"),
                    counter("(Native Alias: 82)"),
                    counter("(Part Score: 1,200)"),
                ],
            }
        ],
    }
    assert parser.parse_item(page)[0].to_variant_key() == "i1:10;6@pt-6001"


def test_collection_counter_format_requires_a_decorated_definition(catalog):
    parser = EconParser(catalog)
    descriptions = [counter("     Native Score: 31"), counter("     Part Score: 7")]
    plain = parser.parse_item({"market_hash_name": "Sample Launcher", "descriptions": descriptions})
    decorated = parser.parse_item(
        {
            "market_hash_name": "Sample Finish Sample Launcher (Factory New)",
            "descriptions": descriptions,
        }
    )
    assert plain.extra.strange_parts == ()
    assert decorated.to_variant_key() == "i1:10;15;pk23;w1@pt-6001"


@pytest.mark.parametrize(
    "description",
    [
        {"value": "(Part Score: 1)"},
        counter("(Part Score: 1)", name="user"),
        counter("(Part Score: 1)", color="ffffff"),
        counter("(Part Score: 1)", type="html"),
        counter("(Part Score (only sample map): 1)"),
        counter("(Part Score: 1,23)"),
        counter("(Part Score: -1)"),
        counter("(Unmapped score: 0)"),
    ],
)
def test_counter_extraction_requires_canonical_unfiltered_source_evidence(catalog, description):
    item = EconParser(catalog).parse_item({"defindex": 10, "descriptions": [description]})
    assert item.extra.strange_parts == ()


def test_unknown_native_layout_does_not_infer_parts_but_keeps_explicit_parts(catalog):
    parser = EconParser(catalog)
    raw = {"defindex": 123, "descriptions": [counter("(Part Score: 0)")]}
    assert parser.parse_item(raw).extra.strange_parts == ()
    raw["descriptions"].append({"value": "Strange Part: Part Score"})
    assert parser.parse_item(raw).extra.strange_parts == (6001,)


def test_coarse_market_definition_cannot_supply_a_native_layout(catalog):
    item = EconParser(catalog).parse_item(
        {"market_hash_name": "Sample Key", "descriptions": [counter("(Part Score: 12)")]}
    )
    assert item.meta.market_definition_alias
    assert item.extra.strange_parts == ()


def test_counter_in_recipe_output_is_not_a_part_on_the_fabricator(catalog):
    item = EconParser(catalog).parse_item(
        {
            "defindex": 10,
            "descriptions": [
                {
                    "value": "You will receive all of the following outputs once all of the inputs are fulfilled."
                },
                counter("(Part Score: 12)"),
            ],
        }
    )
    assert item.extra.strange_parts == ()


def test_snapshot_preserves_known_empty_layout_and_legacy_unknown_layout(catalog):
    snapshot = build_memory_provider_snapshot(catalog)
    assert "builtin_strange_scores" not in snapshot["schema_items"]["12"]
    restored, _ = load_memory_provider_from_snapshot(snapshot)
    assert restored.schema_items[10].builtin_strange_scores == ("Native Score",)
    assert restored.schema_items[11].builtin_strange_scores == ()
    assert restored.schema_items[12].builtin_strange_scores is None
    assert build_memory_provider_snapshot(restored) == snapshot
    snapshot["schema_items"]["12"]["builtin_strange_scores"] = "Native Score"
    with pytest.raises(ParseError, match="built-in Strange score"):
        load_memory_provider_from_snapshot(snapshot)
