from __future__ import annotations

import pytest

from steamcall_tf2_identity import (
    EconParser,
    MemorySchemaProvider,
    ParseError,
    SpellRef,
    TF2GCParser,
)
from steamcall_tf2_identity.providers import ItemsGameItem, SchemaItem


def test_econ_parser_basic_item(sample_schema) -> None:
    parser = EconParser(sample_schema)
    raw = {
        "appid": 440,
        "assetid": "1",
        "tradable": True,
        "market_hash_name": "Mann Co. Supply Crate Key",
        "tags": [{"category": "Quality", "name": "Unique"}],
        "descriptions": [],
    }

    parsed = parser.parse(parser.extract(raw))

    assert parsed.core.defindex == 5021
    assert parsed.core.quality == 6


def test_econ_validates_wiki_action_defindex_and_does_not_follow_links(sample_schema) -> None:
    parser = EconParser(sample_schema)
    action = {
        "name": "Item Wiki Page...",
        "link": "http://wiki.teamfortress.com/scripts/itemredirect.php?id=205",
    }
    item = parser.parse_item(
        {"market_hash_name": "Professional Killstreak Rocket Launcher", "actions": [action]}
    )
    assert item.to_full_key() == "i1:205;6;kt-3"
    with pytest.raises(ParseError, match="Conflicting defindex evidence"):
        parser.parse_item({"defindex": 18, "actions": [action]})
    ambiguous = {**action, "link": action["link"] + "&id=18"}
    with pytest.raises(ParseError, match="Expected one Wiki action definition"):
        parser.parse_item({"defindex": 205, "actions": [ambiguous]})
    unrelated = {
        **action,
        "link": action["link"].replace("wiki.teamfortress.com", "example.invalid"),
    }
    item = parser.parse_item(
        {"market_hash_name": "Mann Co. Supply Crate Key", "actions": [unrelated]}
    )
    assert item.core.defindex == 5021


def test_econ_preserves_kit_definition_and_resolves_unambiguous_target(sample_schema) -> None:
    item = EconParser(sample_schema).parse_item(
        {
            "market_hash_name": "Professional Killstreak Iron Curtain Kit",
            "actions": [
                {
                    "name": "Item Wiki Page...",
                    "link": (
                        "http://wiki.teamfortress.com/scripts/itemredirect.php?id=6526&lang=en_US"
                    ),
                }
            ],
        }
    )
    assert item.to_full_key() == "i1:6526;6;kt-3;td-298"


def test_econ_does_not_treat_a_cosmetic_named_kit_as_an_applicable_tool() -> None:
    schema = MemorySchemaProvider(schema_items={938: SchemaItem(938, "Coffin Kit")})
    item = EconParser(schema).parse_item(
        {
            "market_hash_name": "Unusual Specialized Killstreak Coffin Kit",
            "actions": [
                {
                    "name": "Item Wiki Page...",
                    "link": (
                        "http://wiki.teamfortress.com/scripts/itemredirect.php?id=938&lang=en_US"
                    ),
                }
            ],
        }
    )
    assert item.to_full_key() == "i1:938;5;kt-2"


def test_econ_does_not_read_crate_series_from_the_loot_list(sample_schema) -> None:
    raw = {
        "defindex": 5738,
        "descriptions": [{"value": "or an Exceedingly Rare Series #3 Unusual Hat!"}],
    }
    assert EconParser(sample_schema).parse_item(raw).core.crate_series is None
    raw["descriptions"].append({"value": " Crate Series #87 "})
    assert EconParser(sample_schema).parse_item(raw).core.crate_series == 87


@pytest.mark.parametrize("entry_type", ["text", "usertext"])
def test_econ_reads_festivized_from_the_steam_attribute_only(sample_schema, entry_type) -> None:
    item = EconParser(sample_schema).parse_item(
        {
            "defindex": 205,
            "descriptions": [{"value": "Festivized", "type": entry_type}],
        }
    )
    assert item.core.festivized == (entry_type == "text")


@pytest.mark.parametrize(
    "line",
    [
        "( Loaner - Cannot be traded, marketed, crafted, or modified )",
        "( Not Tradable, Marketable, Usable in Crafting, or Gift Wrappable )",
    ],
)
def test_econ_respects_steam_non_economy_and_loaner_lines(sample_schema, line) -> None:
    parser = EconParser(sample_schema)
    raw = {"defindex": 205, "descriptions": [{"value": line}]}
    assert parser.parse_item(raw).to_full_key() == "i1:205;6;nc;nt"
    with pytest.raises(ParseError, match="Conflicting tradability evidence"):
        parser.parse_item({**raw, "tradable": True})
    custom = {"defindex": 205, "descriptions": [{"value": line, "type": "usertext"}]}
    assert parser.parse_item(custom).to_full_key() == "i1:205;6"


def test_econ_parser_decorated_item_with_descriptions(sample_schema) -> None:
    parser = EconParser(sample_schema)
    raw = {
        "appid": 440,
        "assetid": "2",
        "tradable": True,
        "market_hash_name": (
            "Professional Killstreak Frozen Aurora Rocket Launcher (Battle Scarred)"
        ),
        "tags": [
            {"category": "Quality", "name": "Strange"},
            {"category": "Exterior", "name": "Battle Scarred"},
        ],
        "descriptions": [
            {"value": "★ Unusual Effect: Isotope"},
            {"value": "Sheen: Team Shine"},
            {"value": "Killstreaker: Fire Horns"},
            {"value": "Paint Color: Team Spirit"},
            {"value": "Strange Part: Headshot Kills"},
            {"value": "Halloween: Exorcism"},
        ],
    }

    parsed = parser.parse(parser.extract(raw))

    assert parsed.core.defindex == 18
    assert parsed.core.quality == 11
    assert parsed.core.effect_id == 702
    assert parsed.core.paintkit_id == 279
    assert parsed.core.wear == 5
    assert parsed.core.killstreak_tier == 3
    assert parsed.extra.paint_id == 5052
    assert parsed.extra.sheen_id == 1
    assert parsed.extra.killstreaker_id == 2005
    assert parsed.extra.strange_parts == (6060,)
    assert parsed.extra.spells == (SpellRef(1009, 1),)


def test_econ_parser_recipe_inputs(sample_schema) -> None:
    parser = EconParser(sample_schema)
    raw = {
        "appid": 440,
        "assetid": "3",
        "tradable": True,
        "market_hash_name": "Strangifier Chemistry Set",
        "tags": [{"category": "Quality", "name": "Unique"}],
        "descriptions": [
            {"value": "Input: 4 x The Fists of Steel"},
            {"value": "Input: 1 x Strange Killing Gloves of Boxing"},
            {"value": "Output: Strangifier"},
            {"value": "Tool Target: Ambassador"},
        ],
    }

    parsed = parser.parse(parser.extract(raw))

    assert parsed.core.defindex == 20005
    assert parsed.core.output_defindex == 6522
    assert parsed.core.target_defindex == 61
    assert len(parsed.extra.recipe_inputs) == 2


def test_econ_parser_uses_market_hash_parser_for_tool_identity(sample_schema) -> None:
    parser = EconParser(sample_schema)
    raw = {
        "appid": 440,
        "assetid": "4",
        "tradable": True,
        "market_hash_name": "Professional Killstreak Iron Curtain Kit Fabricator",
        "tags": [{"category": "Quality", "name": "Unique"}],
        "descriptions": [],
    }

    parsed = parser.parse_item(raw)

    assert parsed.core.defindex == 20003
    assert parsed.core.quality == 6
    assert parsed.core.killstreak_tier == 3
    assert parsed.core.target_defindex == 298
    assert parsed.core.output_defindex == 6526
    assert parsed.core.output_quality == 6


def test_econ_parser_uses_market_hash_parser_for_collectors_chemistry_set(sample_schema) -> None:
    parser = EconParser(sample_schema)
    raw = {
        "appid": 440,
        "assetid": "5",
        "tradable": True,
        "market_hash_name": "Collector's Battalion's Backup Chemistry Set",
        "tags": [{"category": "Quality", "name": "Unique"}],
        "descriptions": [],
    }

    parsed = parser.parse_item(raw)

    assert parsed.core.defindex == 20006
    assert parsed.core.quality == 6
    assert parsed.core.output_defindex == 226
    assert parsed.core.output_quality == 14


def test_econ_parser_accepts_steam_inventory_tag_shape_and_amount(sample_schema) -> None:
    parser = EconParser(sample_schema)
    raw = {
        "appid": 440,
        "assetid": "6",
        "amount": "3",
        "tradable": 1,
        "market_hash_name": "Strange Stardust War Paint (Minimal Wear)",
        "tags": [
            {"category": "Quality", "localized_tag_name": "Strange"},
            {"category": "Exterior", "localized_tag_name": "Minimal Wear"},
        ],
        "descriptions": [],
    }

    parsed = parser.parse_item(raw)

    assert parsed.core.defindex == 9536
    assert parsed.core.quality == 11
    assert parsed.core.paintkit_id == 421
    assert parsed.core.wear == 2
    assert parsed.extra.quantity == 3


def test_econ_parser_preserves_market_hash_crate_series_over_description(
    sample_schema,
) -> None:
    sample_schema.schema_items[5022] = SchemaItem(
        defindex=5022,
        item_name="Mann Co. Supply Crate",
    )
    sample_schema.defindexes_by_name["mann co. supply crate"] = 5022
    parser = EconParser(sample_schema)
    raw = {
        "appid": 440,
        "assetid": "crate-57",
        "tradable": True,
        "market_hash_name": "Mann Co. Supply Crate Series #57",
        "name": "Mann Co. Supply Crate #2",
        "tags": [{"category": "Quality", "name": "Unique"}],
        "descriptions": [{"value": "Series #2"}],
    }

    parsed = parser.parse_item(raw)

    assert parsed.core.defindex == 5022
    assert parsed.core.quality == 6
    assert parsed.core.crate_series == 57
    assert parsed.to_sku() == "5022;6;c57"
    assert parsed.to_full_key() == "i1:5022;6;c57"


def test_econ_resolves_hidden_series_and_ignores_case_loot_effects() -> None:
    schema = MemorySchemaProvider(
        schema_items={5022: SchemaItem(5022, "Sample Case")},
        items_game_items={
            5022: ItemsGameItem("sample case", static_attrs={"set supply crate series": "57"}),
        },
        effects_by_name={"sample effect": 13},
        market_defindexes_by_name={"Sample Market Group": 5022},
    )
    parser = EconParser(schema)
    item = parser.parse_item(
        {
            "market_hash_name": "Sample Case",
            "descriptions": [
                {"value": "Case Global Unusual Effect(s)"},
                {"value": "★ Unusual Effect: Sample Effect"},
                {"value": "★ Unusual Effect: Unmapped Loot Effect"},
            ],
        }
    )
    assert item.core.effect_id is None
    assert item.to_variant_key() == "i1:5022;6;c57"
    gc_item = TF2GCParser(schema).parse_item(
        {"id": "1", "def_index": 5022, "quality": 6, "origin": 0}
    )
    assert gc_item.to_variant_key() == item.to_variant_key()
    assert parser.parse_item({"market_hash_name": "Sample Case #4"}).core.crate_series == 4
    described = parser.parse_item({"defindex": 5022, "descriptions": [{"value": "Series #3"}]})
    assert described.core.crate_series == 3
    alias = parser.parse_item({"market_hash_name": "Sample Market Group"})
    assert alias.meta.market_definition_alias
    assert alias.core.crate_series is None


def test_econ_ignores_usertext_when_parsing_item_traits(sample_schema) -> None:
    parser = EconParser(sample_schema)
    item = parser.parse_item(
        {
            "defindex": 18,
            "descriptions": [
                {"type": "usertext", "value": "( Not Usable in Crafting )"},
                {"type": "usertext", "value": "Series #99"},
                {"type": "usertext", "value": "Input: 2 x Unknown Item"},
                {"type": "usertext", "value": "Case Global Unusual Effect(s)"},
                {"value": "★ Unusual Effect: Isotope"},
            ],
        }
    )

    assert item.to_full_key() == "i1:18;6;u702"
