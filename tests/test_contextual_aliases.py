import pytest

from steamcall_tf2_identity import (
    SKU,
    CompositeSchemaProvider,
    DisplayNameParser,
    EconParser,
    Item,
    ItemDraft,
    ItemsGameItem,
    KeyParseError,
    MarketHashNameParser,
    MemorySchemaProvider,
    ParseError,
    SchemaItem,
    SchemaLookupError,
    SteamInventoryParser,
    build_memory_provider_snapshot,
    load_memory_provider_from_snapshot,
    market_hash_name_to_sku,
)


@pytest.fixture
def catalog() -> MemorySchemaProvider:
    items = {
        10: SchemaItem(10, "Sample Launcher", item_quality=0),
        20: SchemaItem(20, "Sample Launcher"),
        100: SchemaItem(100, "Sample Launcher", item_quality=15),
        101: SchemaItem(101, "Other Launcher", item_quality=15),
        200: SchemaItem(200, "War Paint"),
        300: SchemaItem(300, "Sample Key"),
        301: SchemaItem(301, "Sample Key"),
    }
    return MemorySchemaProvider(
        schema_items=items,
        items_game_items={
            20: ItemsGameItem("Base", prefabs=("paintkit_base",)),
            100: ItemsGameItem("Fixed", static_attrs={"paintkit_proto_def_index": "0"}),
            101: ItemsGameItem("Other", static_attrs={"paintkit_proto_def_index": "1"}),
            200: ItemsGameItem(
                "Applicable",
                static_attrs={"paintkit_proto_def_index": "20"},
                prefabs=("paintkit_tool",),
            ),
        },
        paintkits_by_id={0: "Sample Finish", 1: "Sample Finish", 20: "Sample Pattern"},
        australium_defindexes_by_name={"Sample Launcher": 20},
        market_defindexes_by_name={"Sample Key": 300},
    )


def test_contextual_catalog_resolves_fixed_decorations_with_duplicate_paint_labels(catalog):
    parser = MarketHashNameParser(CompositeSchemaProvider([catalog]))
    assert parser.parse_item("Sample Finish Sample Launcher (Factory New)").to_full_key() == (
        "i1:100;15;pk0;w1"
    )
    assert parser.parse_item("Sample Finish Other Launcher (Factory New)").to_full_key() == (
        "i1:101;15;pk1;w1"
    )


def test_war_paint_resolves_a_tool_and_a_compatible_base(catalog):
    parser = MarketHashNameParser(catalog)
    assert parser.parse_item("Sample Pattern War Paint (Minimal Wear)").to_full_key() == (
        "i1:200;15;pk20;w2"
    )
    assert parser.parse_item(
        "Strange Sample Pattern Sample Launcher (Minimal Wear)"
    ).to_full_key() == ("i1:20;11;pk20;w2")


def test_contextual_resolution_rejects_multiple_catalog_candidates(catalog):
    snapshot = build_memory_provider_snapshot(catalog)
    snapshot["schema_items"]["102"] = {
        "defindex": 102,
        "item_name": "Sample Launcher",
        "item_quality": 15,
    }
    snapshot["items_game_items"]["102"] = {
        "name": "Second matching definition",
        "static_attrs": {"paintkit_proto_def_index": "1"},
    }
    restored, _ = load_memory_provider_from_snapshot(snapshot)
    with pytest.raises(SchemaLookupError, match="Ambiguous decorated"):
        MarketHashNameParser(restored).parse_item("Sample Finish Sample Launcher (Factory New)")


def test_steam_crate_series_disambiguates_catalog_definitions_after_snapshot_roundtrip():
    catalog = MemorySchemaProvider(
        schema_items={
            310: SchemaItem(310, "Sample Munition"),
            311: SchemaItem(311, "Sample Munition"),
        },
        items_game_items={
            310: ItemsGameItem("First", static_attrs={"set supply crate series": "1"}),
            311: ItemsGameItem("Second", static_attrs={"set supply crate series": "2"}),
        },
    )
    restored, _ = load_memory_provider_from_snapshot(build_memory_provider_snapshot(catalog))
    market = MarketHashNameParser(CompositeSchemaProvider([restored]))
    assert market.parse_item("Sample Munition Series #1").to_full_key() == "i1:310;6;c1"
    assert market.parse_item("Sample Munition Series #2").to_full_key() == "i1:311;6;c2"
    with pytest.raises(SchemaLookupError, match="Ambiguous item name"):
        market.parse_item("Sample Munition Series #3")
    with pytest.raises(SchemaLookupError, match="Ambiguous item name"):
        market.parse_item("Sample Munition")

    page = {
        "assets": [{"assetid": "1", "classid": "8", "instanceid": "0"}],
        "descriptions": [
            {"classid": "8", "instanceid": "0", "market_hash_name": "Sample Munition Series #2"}
        ],
    }
    item = SteamInventoryParser(restored).parse_item(page)[0]
    assert item.to_full_key() == "i1:311;6;c2"
    assert SKU.to_string(item) == "311;6;c2"


def test_crate_series_rejects_competing_catalog_definitions():
    catalog = MemorySchemaProvider(
        schema_items={310: SchemaItem(310, "Sample Crate"), 311: SchemaItem(311, "Sample Crate")},
        items_game_items={
            310: ItemsGameItem("First", static_attrs={"set supply crate series": "2"}),
            311: ItemsGameItem("Second", static_attrs={"set supply crate series": "2"}),
        },
    )
    with pytest.raises(SchemaLookupError, match="Ambiguous crate series"):
        MarketHashNameParser(catalog).parse_item("Sample Crate Series #2")


def test_steam_wiki_action_keeps_two_definitions_with_the_same_market_name(catalog):
    page = {
        "assets": [
            {"assetid": "1", "classid": "8", "instanceid": "0"},
            {"assetid": "2", "classid": "9", "instanceid": "0"},
        ],
        "descriptions": [
            {
                "classid": classid,
                "instanceid": "0",
                "market_hash_name": "Sample Key",
                "actions": [
                    {
                        "name": "Item Wiki Page...",
                        "link": (
                            f"https://wiki.teamfortress.com/scripts/itemredirect.php?id={definition}&lang=en_US"
                        ),
                    }
                ],
            }
            for classid, definition in (("8", 300), ("9", 301))
        ],
    }
    items = SteamInventoryParser(catalog).parse_item(page)
    assert [item.to_full_key() for item in items] == ["i1:300;6", "i1:301;6"]
    assert all(not item.meta.market_definition_alias for item in items)


def test_steam_wiki_action_constrains_decorated_definition_before_effect_prefix(catalog):
    catalog.effects_by_name["sample finish"] = 13
    catalog.effects_by_name["burning flames"] = 14
    econ = EconParser(catalog)
    item = econ.parse_item(
        {
            "market_hash_name": "Unusual Sample Finish Sample Launcher (Factory New)",
            "actions": [
                {
                    "name": "Item Wiki Page...",
                    "link": (
                        "http://wiki.teamfortress.com/scripts/itemredirect.php?id=100&lang=en_US"
                    ),
                }
            ],
            "descriptions": [{"value": "★ Unusual Effect: Burning Flames"}],
        }
    )
    assert item.core.defindex == 100
    assert item.core.paintkit_id == 0
    assert item.core.wear == 1
    assert item.core.effect_id == 14


def test_unqualified_name_does_not_use_australium_mapping(catalog):
    parser = MarketHashNameParser(catalog)
    with pytest.raises(SchemaLookupError):
        parser.parse_item("Sample Launcher")
    assert parser.parse_item("Strange Australium Sample Launcher").to_full_key() == "i1:20;11;a"


def test_market_alias_has_coarse_scope_and_no_variant_key(catalog):
    result = MarketHashNameParser(catalog).parse_result("Sample Key")
    item = result.item
    assert item.meta.market_definition_alias
    assert "defindex" in result.unknown_traits
    assert item.to_match_key("pricing") == "i1:300;6"
    assert item.to_match_key("listing") == "i1:300;6"
    with pytest.raises(KeyParseError):
        item.to_variant_key()
    with pytest.raises(KeyParseError):
        item.to_full_key()
    with pytest.raises(KeyParseError):
        item.to_match_key("exact_instance")
    with pytest.raises(ParseError, match="market definition alias"):
        SKU.project(item)
    with pytest.raises(ParseError, match="market definition alias"):
        market_hash_name_to_sku("Sample Key", catalog)
    assert Item.from_flat_dict(item.to_flat_dict()) == item
    assert ItemDraft.from_item(item).to_item() == item
    assert "market_definition_alias" not in item.to_flat_dict(include_meta=False)


def test_market_alias_requires_market_evidence_and_respects_exact_definition(catalog):
    econ = EconParser(catalog)
    with pytest.raises(SchemaLookupError):
        DisplayNameParser(catalog).parse_item("Sample Key")
    with pytest.raises(SchemaLookupError):
        econ.parse_item({"name": "Sample Key"})
    assert econ.parse_item({"market_hash_name": "Sample Key"}).meta.market_definition_alias
    precise = econ.parse_item({"market_hash_name": "Sample Key", "defindex": 301})
    assert not precise.meta.market_definition_alias
    assert precise.to_variant_key() == "i1:301;6"
    assert precise.to_sku() == "301;6"


def test_market_alias_schema_roundtrip(catalog):
    snapshot = build_memory_provider_snapshot(catalog)
    restored, _ = load_memory_provider_from_snapshot(snapshot)
    assert build_memory_provider_snapshot(restored) == snapshot
    assert restored.get_decorated_definition("Sample Pattern", "Sample Launcher") == (20, 20)
    assert restored.get_market_defindex_by_name("Sample Key") == 300


@pytest.mark.parametrize("line", ["( Not Usable in Crafting )", "not usable in crafting"])
def test_econ_and_steam_record_explicit_crafting_restriction(line, catalog):
    descriptions = [{"value": line}]
    econ = EconParser(catalog)
    direct = econ.parse_item({"defindex": 20, "tradable": True, "descriptions": descriptions})
    assert direct.to_full_key() == "i1:20;6;nc"
    steam = SteamInventoryParser(catalog)
    page = {
        "assets": [{"assetid": "1", "classid": "8", "instanceid": "0"}],
        "descriptions": [
            {"classid": "8", "instanceid": "0", "defindex": 20, "descriptions": descriptions}
        ],
    }
    assert next(steam.iter_items(page)).to_variant_key() == "i1:20;6;nc"


def test_crafting_description_uses_complete_line_and_preserves_name_qualifier(catalog):
    parser = EconParser(catalog)
    assert parser.parse_item(
        {"defindex": 20, "descriptions": [{"value": '"Not Usable in Crafting"'}]}
    ).core.craftable
    assert not parser.parse_item(
        {"market_hash_name": "Uncraftable Australium Sample Launcher"}
    ).core.craftable
