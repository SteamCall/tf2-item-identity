from __future__ import annotations

import pytest

from steamcall_tf2_identity import ParseError, SteamInventoryParser
from steamcall_tf2_identity.model.item import RecipeInput, SpellRef
from steamcall_tf2_identity.providers import ItemsGameItem, SchemaItem


def test_steam_inventory_parser_merges_assets_and_descriptions(sample_schema) -> None:
    parser = SteamInventoryParser(sample_schema)
    raw = {
        "success": 1,
        "total_inventory_count": 2,
        "assets": [
            {
                "appid": 440,
                "contextid": "2",
                "assetid": "asset-key",
                "classid": "class-key",
                "instanceid": "0",
                "amount": "4",
            },
            {
                "appid": 440,
                "contextid": "2",
                "assetid": "asset-decorated",
                "classid": "class-decorated",
                "instanceid": "0",
                "amount": "1",
            },
        ],
        "descriptions": [
            {
                "appid": 440,
                "classid": "class-key",
                "instanceid": "0",
                "name": "Mann Co. Supply Crate Key",
                "market_hash_name": "Mann Co. Supply Crate Key",
                "tradable": 1,
                "type": "Tool",
                "tags": [
                    {
                        "category": "Quality",
                        "localized_tag_name": "Unique",
                    }
                ],
                "descriptions": [],
            },
            {
                "appid": 440,
                "classid": "class-decorated",
                "instanceid": "0",
                "name": "Rocket Launcher",
                "market_hash_name": (
                    "Professional Killstreak Frozen Aurora Rocket Launcher (Battle Scarred)"
                ),
                "tradable": 1,
                "type": "Primary weapon",
                "tags": [
                    {
                        "category": "Quality",
                        "localized_tag_name": "Strange",
                    },
                    {
                        "category": "Exterior",
                        "localized_tag_name": "Battle Scarred",
                    },
                ],
                "descriptions": [
                    {"value": "★ Unusual Effect: Isotope"},
                    {"value": "Sheen: Team Shine"},
                    {"value": "Killstreaker: Fire Horns"},
                ],
            },
        ],
    }

    items = parser.parse_item(raw)

    assert len(items) == 2

    key = items[0]
    assert key.core.defindex == 5021
    assert key.core.quality == 6
    assert key.extra.quantity == 4
    assert key.meta.asset_id == "asset-key"

    decorated = items[1]
    assert decorated.core.defindex == 18
    assert decorated.core.quality == 11
    assert decorated.core.paintkit_id == 279
    assert decorated.core.wear == 5
    assert decorated.core.effect_id == 702
    assert decorated.extra.sheen_id == 1
    assert decorated.extra.killstreaker_id == 2005
    assert decorated.meta.asset_id == "asset-decorated"


def test_steam_inventory_parser_raises_for_missing_description(sample_schema) -> None:
    parser = SteamInventoryParser(sample_schema)
    raw = {
        "assets": [
            {
                "appid": 440,
                "contextid": "2",
                "assetid": "missing",
                "classid": "unknown-class",
                "instanceid": "0",
                "amount": "1",
            }
        ],
        "descriptions": [],
    }

    try:
        list(parser.iter_items(raw))
    except KeyError as exc:
        assert "Missing description" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("Expected missing description KeyError")


def test_steam_inventory_parser_ignores_case_global_unusual_effect_list(sample_schema) -> None:
    sample_schema.items_game_items[5806] = ItemsGameItem(
        "sample case", static_attrs={"set supply crate series": "57"}
    )
    parser = SteamInventoryParser(sample_schema)
    raw = {
        "assets": [
            {
                "appid": 440,
                "contextid": "2",
                "assetid": "asset-case",
                "classid": "class-case",
                "instanceid": "0",
                "amount": "1",
            }
        ],
        "descriptions": [
            {
                "appid": 440,
                "classid": "class-case",
                "instanceid": "0",
                "name": "Blue Moon Case",
                "market_hash_name": "Blue Moon Case",
                "tradable": 1,
                "type": "Crate",
                "tags": [
                    {
                        "category": "Quality",
                        "localized_tag_name": "Unique",
                    },
                    {
                        "category": "Type",
                        "localized_tag_name": "Crate",
                    },
                ],
                "descriptions": [
                    {"value": "Case Global Unusual Effect(s)"},
                    {"value": "★ Unusual Effect: Sunbeams"},
                    {"value": "★ Unusual Effect: Smoking"},
                ],
            }
        ],
    }

    item = parser.parse_item(raw)[0]

    assert item.core.defindex == 5806
    assert item.core.quality == 6
    assert item.core.effect_id is None
    assert item.core.crate_series == 57
    assert next(parser.iter_econ_items(raw))["descriptions"] == []


def test_steam_inventory_parser_preserves_market_hash_crate_series_over_description(
    sample_schema,
) -> None:
    sample_schema.schema_items[5022] = SchemaItem(
        defindex=5022,
        item_name="Mann Co. Supply Crate",
    )
    sample_schema.defindexes_by_name["mann co. supply crate"] = 5022
    parser = SteamInventoryParser(sample_schema)
    raw = {
        "assets": [
            {
                "appid": 440,
                "contextid": "2",
                "assetid": "asset-crate-57",
                "classid": "class-crate-57",
                "instanceid": "0",
                "amount": "1",
            }
        ],
        "descriptions": [
            {
                "appid": 440,
                "classid": "class-crate-57",
                "instanceid": "0",
                "name": "Mann Co. Supply Crate #2",
                "market_hash_name": "Mann Co. Supply Crate Series #57",
                "tradable": 1,
                "type": "Crate",
                "tags": [
                    {
                        "category": "Quality",
                        "localized_tag_name": "Unique",
                    },
                    {
                        "category": "Type",
                        "localized_tag_name": "Crate",
                    },
                ],
                "descriptions": [{"value": "Series #2"}],
            }
        ],
    }

    item = parser.parse_item(raw)[0]

    assert item.core.defindex == 5022
    assert item.core.quality == 6
    assert item.core.crate_series == 57
    assert item.to_full_key() == "i1:5022;6;c57"


def test_steam_inventory_reads_combined_crafting_and_trade_restriction(sample_schema) -> None:
    parser = SteamInventoryParser(sample_schema)
    raw = {
        "assets": [{"assetid": "1", "classid": "1", "instanceid": "0"}],
        "descriptions": [
            {
                "classid": "1",
                "instanceid": "0",
                "defindex": 18,
                "descriptions": [{"value": "( Not Tradable, Marketable, or Usable in Crafting )"}],
            }
        ],
    }
    assert parser.parse_item(raw)[0].to_full_key() == "i1:18;6;nc;nt"
    raw["descriptions"][0]["tradable"] = 0
    assert parser.parse_item(raw)[0].to_full_key() == "i1:18;6;nc;nt"
    raw["descriptions"][0]["tradable"] = 1
    with pytest.raises(ParseError, match="Conflicting tradability"):
        parser.parse_item(raw)


def test_steam_inventory_parser_parses_halloween_spell_suffix(sample_schema) -> None:
    sample_schema.schema_items[879] = SchemaItem(defindex=879, item_name="Distinguished Rogue")
    sample_schema.defindexes_by_name["distinguished rogue"] = 879
    sample_schema.paints_by_name["aged moustache grey"] = 5038
    sample_schema.paints_by_id[5038] = "Aged Moustache Grey"

    parser = SteamInventoryParser(sample_schema)
    raw = {
        "success": 1,
        "total_inventory_count": 1,
        "assets": [
            {
                "appid": 440,
                "contextid": "2",
                "assetid": "asset-spell",
                "classid": "class-spell",
                "instanceid": "0",
                "amount": "1",
            }
        ],
        "descriptions": [
            {
                "appid": 440,
                "classid": "class-spell",
                "instanceid": "0",
                "name": "Genuine Distinguished Rogue",
                "market_hash_name": "Genuine Distinguished Rogue",
                "tradable": 1,
                "type": "Apparel",
                "tags": [
                    {"category": "Quality", "localized_tag_name": "Genuine"},
                    {"category": "Type", "localized_tag_name": "Cosmetic"},
                ],
                "descriptions": [
                    {"value": "Paint Color: Aged Moustache Grey"},
                    {"value": "Halloween: Voices from Below (spell only active during event)"},
                ],
            }
        ],
    }

    item = parser.parse_item(raw)[0]

    assert item.core.defindex == 879
    assert item.core.quality == 1
    assert item.extra.paint_id == 5038
    assert item.extra.spells == (SpellRef(1006, 1),)


def test_steam_inventory_parser_parses_fabricator_output_meta_and_uses(sample_schema) -> None:
    sample_schema.schema_items[609] = SchemaItem(defindex=609, item_name="Scottish Handshake")
    sample_schema.defindexes_by_name["scottish handshake"] = 609
    sample_schema.defindexes_by_name.update(
        {
            "battle-worn robot money furnace": 70001,
            "battle-worn robot kb-808": 70002,
            "pristine robot currency digester": 70003,
            "pristine robot brainstorm bulb": 70004,
        }
    )

    parser = SteamInventoryParser(sample_schema)
    raw = {
        "success": 1,
        "total_inventory_count": 1,
        "assets": [
            {
                "appid": 440,
                "contextid": "2",
                "assetid": "asset-fabricator",
                "classid": "class-fabricator",
                "instanceid": "0",
                "amount": "1",
            }
        ],
        "descriptions": [
            {
                "appid": 440,
                "classid": "class-fabricator",
                "instanceid": "0",
                "name": "Professional Killstreak Scottish Handshake Kit Fabricator",
                "market_hash_name": "Professional Killstreak Scottish Handshake Kit Fabricator",
                "tradable": 1,
                "type": "Recipe",
                "tags": [
                    {"category": "Quality", "localized_tag_name": "Unique"},
                    {"category": "Type", "localized_tag_name": "Recipe"},
                ],
                "descriptions": [
                    {"value": "The following are the inputs that must be fulfilled."},
                    {"value": "Unique Specialized Killstreak Item x 2"},
                    {"value": "Battle-Worn Robot Money Furnace x 10"},
                    {"value": "Battle-Worn Robot KB-808 x 6"},
                    {"value": "Pristine Robot Currency Digester x 2"},
                    {"value": "Pristine Robot Brainstorm Bulb x 1"},
                    {
                        "value": (
                            "You will receive all of the following outputs once all of the "
                            "inputs are fulfilled."
                        )
                    },
                    {"value": "Professional Killstreak Scottish Handshake Kit"},
                    {"value": "(Killstreaker: Cerebral Discharge, Sheen: Manndarin)"},
                    {"value": "This is a limited use item. Uses: 1"},
                ],
            }
        ],
    }

    item = parser.parse_item(raw)[0]

    assert item.core.defindex == 20003
    assert item.core.quality == 6
    assert item.core.killstreak_tier == 3
    assert item.core.target_defindex == 609
    assert item.core.output_defindex == 6526
    assert item.extra.sheen_id == 6
    assert item.extra.killstreaker_id == 2002
    assert item.extra.uses_remaining == 1
    assert item.extra.recipe_inputs == (
        RecipeInput(defindex=70004, quality=6, quantity=1, killstreak_tier=None),
        RecipeInput(defindex=70003, quality=6, quantity=2, killstreak_tier=None),
        RecipeInput(defindex=None, quality=6, quantity=2, killstreak_tier=2),
        RecipeInput(defindex=70002, quality=6, quantity=6, killstreak_tier=None),
        RecipeInput(defindex=70001, quality=6, quantity=10, killstreak_tier=None),
    )


def test_steam_inventory_parser_parses_specialized_fabricator_sheen_only_meta(
    sample_schema,
) -> None:
    sample_schema.schema_items[30667] = SchemaItem(defindex=30667, item_name="Batsaber")
    sample_schema.defindexes_by_name["batsaber"] = 30667
    sample_schema.defindexes_by_name.update(
        {
            "battle-worn robot taunt processor": 70005,
            "battle-worn robot money furnace": 70001,
            "battle-worn robot kb-808": 70002,
            "reinforced robot bomb stabilizer": 70006,
        }
    )

    parser = SteamInventoryParser(sample_schema)
    raw = {
        "success": 1,
        "total_inventory_count": 1,
        "assets": [
            {
                "appid": 440,
                "contextid": "2",
                "assetid": "asset-specialized-fabricator",
                "classid": "class-specialized-fabricator",
                "instanceid": "0",
                "amount": "1",
            }
        ],
        "descriptions": [
            {
                "appid": 440,
                "classid": "class-specialized-fabricator",
                "instanceid": "0",
                "name": "Specialized Killstreak Batsaber Kit Fabricator",
                "market_hash_name": "Specialized Killstreak Batsaber Kit Fabricator",
                "tradable": 1,
                "type": "Recipe",
                "tags": [
                    {"category": "Quality", "localized_tag_name": "Unique"},
                    {"category": "Type", "localized_tag_name": "Recipe"},
                ],
                "descriptions": [
                    {"value": "The following are the inputs that must be fulfilled."},
                    {"value": "Unique Killstreak Item x 1"},
                    {"value": "Battle-Worn Robot Taunt Processor x 13"},
                    {"value": "Battle-Worn Robot Money Furnace x 8"},
                    {"value": "Battle-Worn Robot KB-808 x 3"},
                    {"value": "Reinforced Robot Bomb Stabilizer x 5"},
                    {
                        "value": (
                            "You will receive all of the following outputs once all of the "
                            "inputs are fulfilled."
                        )
                    },
                    {"value": "Specialized Killstreak Batsaber Kit"},
                    {"value": "(Sheen: Hot Rod)"},
                    {"value": "This is a limited use item. Uses: 1"},
                ],
            }
        ],
    }

    item = parser.parse_item(raw)[0]

    assert item.core.defindex == 20002
    assert item.core.quality == 6
    assert item.core.killstreak_tier == 2
    assert item.core.target_defindex == 30667
    assert item.core.output_defindex == 6523
    assert item.extra.sheen_id == 4
    assert item.extra.killstreaker_id is None
    assert item.extra.uses_remaining == 1
