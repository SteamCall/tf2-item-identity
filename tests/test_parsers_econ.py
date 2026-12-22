from __future__ import annotations

from steamcall_tf2_identity import EconParser, SpellRef
from steamcall_tf2_identity.providers import SchemaItem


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
