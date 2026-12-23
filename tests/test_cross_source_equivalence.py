from __future__ import annotations

import pytest

from steamcall_tf2_identity import (
    BptfParser,
    EconParser,
    Keys,
    NameFormatter,
    ParseError,
    SchemaLookupError,
    TF2APIParser,
    TF2GCParser,
)
from steamcall_tf2_identity.parsers.gc import ATTRIBUTE_SEPARATOR
from steamcall_tf2_identity.providers import (
    MemorySchemaProvider,
    SchemaItem,
    build_memory_provider_snapshot,
    load_memory_provider_from_snapshot,
)


@pytest.fixture
def fabricator_catalog():
    return MemorySchemaProvider(
        schema_items={
            0: SchemaItem(0, "Sample Bat", item_quality=0),
            190: SchemaItem(190, "Sample Bat"),
            6523: SchemaItem(6523, "Specialized Killstreak Kit"),
            20002: SchemaItem(20002, "Specialized Killstreak Kit Fabricator"),
        },
    )


@pytest.mark.parametrize("target", [0, 190])
def test_fabricator_preserves_numeric_output_target(fabricator_catalog, target):
    gc = TF2GCParser(fabricator_catalog).parse_item(
        {
            "id": "synthetic-fabricator",
            "def_index": 20002,
            "quality": 6,
            "origin": 0,
            "attribute": [
                {
                    "def_index": 2000,
                    "value": {
                        "defIndex": 6523,
                        "itemQuality": 6,
                        "componentFlags": 1,
                        "attributesString": ATTRIBUTE_SEPARATOR.join(("2012", str(target))),
                    },
                },
            ],
        }
    )
    api = TF2APIParser(fabricator_catalog).parse_item(
        {
            "id": 1,
            "defindex": 20002,
            "quality": 6,
            "attributes": [
                {
                    "defindex": 2000,
                    "itemdef": 6523,
                    "quality": 6,
                    "is_output": True,
                    "attributes": [{"defindex": 2012, "value": target}],
                },
            ],
        }
    )
    expected = f"i1:20002;6;kt-2;td-{target};od-6523;oq-6"
    assert gc.to_full_key() == api.to_full_key() == expected
    assert Keys.parse(expected).core.target_defindex == target


def test_fabricator_shell_and_output_name_do_not_disambiguate_target(fabricator_catalog):
    with pytest.raises(SchemaLookupError, match="Ambiguous item name"):
        EconParser(fabricator_catalog).parse_item(
            {
                "market_hash_name": "Specialized Killstreak Sample Bat Kit Fabricator",
                "actions": [
                    {
                        "name": "Item Wiki Page...",
                        "link": "http://wiki.teamfortress.com/scripts/itemredirect.php?id=20002",
                    },
                ],
                "descriptions": [
                    {
                        "value": (
                            "You will receive all of the following outputs once all of the "
                            "inputs are fulfilled."
                        ),
                    },
                    {"value": "Specialized Killstreak Sample Bat Kit"},
                ],
            }
        )


@pytest.fixture
def confirmed_strangifier_recipe():
    catalog = MemorySchemaProvider(
        schema_items={
            44: SchemaItem(44, "Sample Ingredient"),
            343: SchemaItem(343, "Sample Cosmetic"),
            6522: SchemaItem(6522, "Strangifier"),
            6528: SchemaItem(6528, "Strangifier"),
            20005: SchemaItem(20005, "Strangifier Chemistry Set"),
        },
        recipe_outputs_by_target={20005: {343: 6522}},
    )
    input_header = "The following are the inputs that must be fulfilled."
    output_header = (
        "You will receive all of the following outputs once all of the inputs are fulfilled."
    )
    econ = {
        "market_hash_name": "Sample Cosmetic Strangifier Chemistry Set",
        "actions": [
            {
                "name": "Item Wiki Page...",
                "link": (
                    "http://wiki.teamfortress.com/scripts/itemredirect.php?id=20005&lang=en_US"
                ),
            }
        ],
        "descriptions": [
            {"value": input_header},
            {"value": "Sample Ingredient x 2"},
            {"value": output_header},
            {"value": "Sample Cosmetic Strangifier"},
        ],
    }
    return catalog, econ


def test_confirmed_strangifier_output_matches_gc_api_and_econ(confirmed_strangifier_recipe):
    catalog, econ = confirmed_strangifier_recipe
    schema, _ = load_memory_provider_from_snapshot(build_memory_provider_snapshot(catalog))
    gc = TF2GCParser(schema).parse_item(
        {
            "id": "gc-recipe",
            "def_index": 20005,
            "quality": 6,
            "origin": 0,
            "attribute": [
                {"def_index": 2000, "value": {"defIndex": 44, "itemQuality": 6, "numRequired": 2}},
                {
                    "def_index": 2001,
                    "value": {
                        "defIndex": 6522,
                        "itemQuality": 6,
                        "componentFlags": 1,
                        "attributesString": ATTRIBUTE_SEPARATOR.join(("2012", "343")),
                    },
                },
            ],
        }
    )
    api = TF2APIParser(schema).parse_item(
        {
            "id": 1,
            "defindex": 20005,
            "quality": 6,
            "attributes": [
                {"defindex": 2000, "itemdef": 44, "quality": 6, "quantity": 2},
                {
                    "defindex": 2001,
                    "itemdef": 6522,
                    "quality": 6,
                    "is_output": True,
                    "attributes": [{"defindex": 2012, "value": 343}],
                },
            ],
        }
    )
    observed = EconParser(schema).parse_item(econ)
    key = "i1:20005;6;td-343;od-6522;oq-6@ri-44~6~2~x"
    assert {item.to_full_key() for item in (observed, gc, api)} == {key}
    assert Keys.parse(key).extra == observed.extra

    partial_gc = TF2GCParser(schema).parse_item(
        {
            "id": "gc-partial-recipe",
            "def_index": 20005,
            "quality": 6,
            "origin": 0,
            "attribute": [
                {
                    "def_index": 2000,
                    "value": {
                        "defIndex": 44,
                        "itemQuality": 6,
                        "numRequired": 3,
                        "numFulfilled": 1,
                    },
                },
                {
                    "def_index": 2001,
                    "value": {
                        "defIndex": 6522,
                        "itemQuality": 6,
                        "componentFlags": 1,
                        "attributesString": ATTRIBUTE_SEPARATOR.join(("2012", "343")),
                    },
                },
            ],
        }
    )
    assert partial_gc.core == observed.core
    assert partial_gc.extra.recipe_inputs[0].quantity == 3
    assert observed.extra.recipe_inputs[0].quantity == 2


def test_confirmed_recipe_requires_matching_econ_output(confirmed_strangifier_recipe):
    catalog, econ = confirmed_strangifier_recipe
    parser = EconParser(catalog)
    lines = econ["descriptions"][:-1]
    with pytest.raises(SchemaLookupError, match="Missing observed recipe output"):
        parser.parse_item(
            {
                **econ,
                "descriptions": [
                    *lines,
                    {"type": "usertext", "value": "Sample Cosmetic Strangifier"},
                ],
            }
        )
    with pytest.raises(ParseError, match="Conflicting recipe output evidence"):
        parser.parse_item(
            {**econ, "descriptions": [*lines, {"value": "Other Cosmetic Strangifier"}]}
        )
    catalog.recipe_outputs_by_target.clear()
    with pytest.raises(SchemaLookupError, match="Ambiguous item name"):
        parser.parse_item(econ)


def test_cross_source_equivalence_for_basic_key(sample_schema) -> None:
    econ_item = EconParser(sample_schema).parse_item(
        {
            "appid": 440,
            "assetid": "econ-key",
            "tradable": True,
            "market_hash_name": "Mann Co. Supply Crate Key",
            "actions": [
                {
                    "name": "Item Wiki Page...",
                    "link": (
                        "http://wiki.teamfortress.com/scripts/itemredirect.php?id=5021&lang=en_US"
                    ),
                }
            ],
            "tags": [{"category": "Quality", "name": "Unique"}],
            "descriptions": [],
        }
    )
    tf2_api_item = TF2APIParser(sample_schema).parse_item(
        {
            "id": 1,
            "defindex": 5021,
            "quality": 6,
            "quantity": 1,
            "attributes": [],
        }
    )
    gc_item = TF2GCParser(sample_schema).parse_item(
        {
            "id": "gc-key",
            "def_index": 5021,
            "quantity": 1,
            "level": 5,
            "quality": 6,
            "flags": 0,
            "origin": 0,
            "attribute": [],
        }
    )
    bptf_item = BptfParser(sample_schema).parse_item(
        {
            "appid": 440,
            "id": "bptf-key",
            "originalId": "bptf-key",
            "defindex": 5021,
            "quality": {"id": 6, "name": "Unique", "color": "7D6D00"},
            "craftable": True,
            "tradable": True,
        }
    )

    items = [econ_item, tf2_api_item, gc_item, bptf_item]
    assert {item.to_full_key() for item in items} == {"i1:5021;6"}

    formatter = NameFormatter(sample_schema)
    assert {formatter.format_name(item) for item in items} == {"Mann Co. Supply Crate Key"}


def test_cross_source_equivalence_for_decorated_premium_item(sample_schema) -> None:
    sample_schema.defindexes_by_name["rocket launcher"] = 205

    econ_item = EconParser(sample_schema).parse_item(
        {
            "appid": 440,
            "assetid": "econ-premium",
            "tradable": True,
            "market_hash_name": (
                "Professional Killstreak Festivized Australium Frozen Aurora "
                "Rocket Launcher (Battle Scarred)"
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
    )
    tf2_api_item = TF2APIParser(sample_schema).parse_item(
        {
            "id": 2,
            "defindex": 205,
            "quality": 11,
            "quantity": 1,
            "attributes": [
                {"defindex": 2041, "value": 702},
                {"defindex": 2027, "float_value": 1},
                {"defindex": 2053, "float_value": 1},
                {"defindex": 142, "value": 0xFF7F7F},
                {"defindex": 725, "float_value": 1.0},
                {"defindex": 834, "value": 279},
                {"defindex": 2025, "float_value": 3},
                {"defindex": 2014, "float_value": 1},
                {"defindex": 2013, "float_value": 2005},
                {"defindex": 1009, "float_value": 1},
                {"defindex": 380, "float_value": 33},
            ],
        }
    )
    gc_item = TF2GCParser(sample_schema).parse_item(
        {
            "id": "gc-premium",
            "def_index": 205,
            "quantity": 1,
            "level": 10,
            "quality": 11,
            "flags": 0,
            "origin": 0,
            "attribute": [
                {"def_index": 2041, "value": 702},
                {"def_index": 2027, "value": 1},
                {"def_index": 2053, "value": 1},
                {"def_index": 142, "value": 0xFF7F7F},
                {"def_index": 725, "value": 1.0},
                {"def_index": 834, "value": 279},
                {"def_index": 2025, "value": 3},
                {"def_index": 2014, "value": 1},
                {"def_index": 2013, "value": 2005},
                {"def_index": 1009, "value": 1},
                {"def_index": 380, "value": 33},
            ],
        }
    )
    bptf_item = BptfParser(sample_schema).parse_item(
        {
            "appid": 440,
            "id": "bptf-premium",
            "originalId": "bptf-premium",
            "defindex": 205,
            "quality": {"id": 11, "name": "Strange", "color": "CF6A32"},
            "tradable": True,
            "craftable": True,
            "australium": True,
            "festivized": True,
            "particle": {"id": 702, "name": "Isotope"},
            "texture": {"id": 279, "name": "Frozen Aurora"},
            "wearTier": {"id": 5, "name": "Battle Scarred"},
            "paint": {"id": 5052, "name": "Team Spirit"},
            "killstreakTier": 3,
            "sheen": {"id": 1, "name": "Team Shine"},
            "killstreaker": {"id": 2005, "name": "Fire Horns"},
            "spells": [{"name": "Exorcism"}],
            "strangeParts": [{"killEater": {"item": {"defindex": 6060}}}],
        }
    )

    items = [econ_item, tf2_api_item, gc_item, bptf_item]
    assert {item.to_full_key() for item in items} == {
        "i1:205;11;u702;a;pk279;w5;kt-3;f@p-5052;ks-1;ke-2005;sp-1009.1;pt-6060"
    }

    formatter = NameFormatter(sample_schema)
    assert {formatter.format_name(item) for item in items} == {
        "Strange Isotope Festivized Professional Killstreak "
        "Australium Frozen Aurora Rocket Launcher (Battle Scarred)"
    }
