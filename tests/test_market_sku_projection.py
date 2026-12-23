import pytest

from steamcall_tf2_identity import (
    EconParser,
    MemorySchemaProvider,
    ParseError,
    SchemaItem,
    SchemaLookupError,
    SteamInventoryParser,
)
from steamcall_tf2_identity.parsers.econ import EconItem

RECIPE_OUTPUT = (
    "You will receive all of the following outputs once all of the inputs are fulfilled."
)
LOANER = "( Loaner - Cannot be traded, marketed, crafted, or modified )"


@pytest.fixture
def parser():
    return EconParser(
        MemorySchemaProvider(
            schema_items={
                0: SchemaItem(0, "Bat", item_quality=0),
                190: SchemaItem(190, "Bat"),
                343: SchemaItem(343, "Professor Speks"),
                810: SchemaItem(810, "Red-Tape Recorder"),
                831: SchemaItem(831, "Red-Tape Recorder"),
                6522: SchemaItem(6522, "Strangifier"),
                20005: SchemaItem(20005, "Strangifier Chemistry Set"),
            },
            recipe_outputs_by_target={20005: {343: 6522}},
            sheens_by_name={"Hot Rod": 7},
            killstreakers_by_name={"Tornado": 2004},
        )
    )


def _action(defindex: int) -> list[dict[str, str]]:
    return [
        {
            "name": "Item Wiki Page...",
            "link": f"http://wiki.teamfortress.com/scripts/itemredirect.php?id={defindex}",
        },
    ]


@pytest.mark.parametrize(
    "prefix,defindex,tier", [("", 6527, 1), ("Specialized ", 6523, 2), ("Professional ", 6526, 3)]
)
def test_killstreak_kit_uses_separate_market_target(parser, prefix, defindex, tier):
    kit = {
        "actions": _action(defindex),
        "market_hash_name": f"{prefix}Killstreak Bat Kit",
        "descriptions": [
            {"value": "This Killstreak Kit can be applied to a Bat."},
            {"value": "( Not Usable in Crafting )"},
        ],
    }
    projection = parser.project_market_sku(kit)
    assert projection.sku == f"{defindex};6;uncraftable;kt-{tier};td-190"
    assert projection.inferred_fields == ("target_defindex",)
    with pytest.raises(SchemaLookupError, match="Ambiguous item name"):
        parser.parse_item(kit)


def test_professional_kit_reports_effects_omitted_from_common_sku(parser):
    kit = {
        "actions": _action(6526),
        "market_hash_name": "Professional Killstreak Bat Kit",
        "descriptions": [
            {"value": "This Killstreak Kit can be applied to a Bat."},
            {"value": "(Killstreaker: Tornado, Sheen: Hot Rod)"},
        ],
    }
    projection = parser.project_market_sku(kit)
    assert projection.sku == "6526;6;kt-3;td-190"
    assert projection.omitted_fields == ("sheen_id", "killstreaker_id")


@pytest.mark.parametrize(
    "root,lines,error",
    [
        (
            5726,
            [{"value": "This Killstreak Kit can be applied to a Bat."}],
            "Unexpected definition",
        ),
        (
            6527,
            [{"type": "usertext", "value": "This Killstreak Kit can be applied to a Bat."}],
            "Missing official",
        ),
        (
            6527,
            [{"value": "This Killstreak Kit can be applied to a Pistol."}],
            "Conflicting Killstreak Kit",
        ),
        (
            6527,
            [
                {"value": "This Killstreak Kit can be applied to a Bat."},
                {"value": "( Not Tradable, Marketable, or Usable in Crafting )"},
            ],
            "Conflicting tradability",
        ),
    ],
)
def test_kit_projection_requires_matching_source_evidence(parser, root, lines, error):
    kit = {
        "actions": _action(root),
        "tradable": True,
        "market_hash_name": "Killstreak Bat Kit",
        "descriptions": lines,
    }
    with pytest.raises(ParseError, match=error):
        parser.project_market_sku(kit)


def test_market_sku_does_not_override_an_official_loaner_line(parser):
    kit = {
        "defindex": 6527,
        "market_hash_name": "Killstreak Bat Kit",
        "tradable": True,
        "marketable": True,
        "descriptions": [
            {"value": "This Killstreak Kit can be applied to a Bat."},
            {"type": "text", "value": LOANER},
        ],
    }
    with pytest.raises(ParseError, match="Conflicting tradability evidence"):
        parser.project_market_sku(kit)

    kit["descriptions"][1]["type"] = "usertext"
    assert parser.project_market_sku(kit).sku == "6527;6;kt-1;td-190"


def test_inventory_consumers_can_keep_exact_items_projections_and_loaners_distinct(parser):
    inventory = SteamInventoryParser(parser.schema)
    page = {
        "success": 1,
        "assets": [
            {
                "appid": 440,
                "contextid": "2",
                "assetid": str(i),
                "classid": str(i),
                "instanceid": "0",
            }
            for i in range(1, 4)
        ],
        "descriptions": [
            {"classid": "1", "instanceid": "0", "defindex": 190, "market_hash_name": "Bat"},
            {
                "classid": "2",
                "instanceid": "0",
                "defindex": 190,
                "market_hash_name": "Bat",
                "tradable": 1,
                "marketable": 1,
                "descriptions": [{"type": "text", "value": LOANER}],
            },
            {
                "classid": "3",
                "instanceid": "0",
                "market_hash_name": "Killstreak Bat Kit",
                "actions": _action(6527),
                "descriptions": [
                    {"type": "text", "value": "This Killstreak Kit can be applied to a Bat."}
                ],
            },
        ],
    }
    ordinary, loaner, kit = inventory.iter_econ_items(page)
    econ = inventory.econ_parser
    assert ordinary["assetid"] == "1"
    assert econ.parse_item(ordinary).to_full_key() == "i1:190;6"

    assert loaner["assetid"] == "2" and loaner["tradable"] and loaner["marketable"]
    with pytest.raises(ParseError, match="Conflicting tradability evidence"):
        econ.parse_item(loaner)
    with pytest.raises(SchemaLookupError, match="No reviewed market SKU"):
        econ.project_market_sku(loaner)

    assert kit["assetid"] == "3"
    with pytest.raises(SchemaLookupError, match="Ambiguous item name"):
        econ.parse_item(kit)
    projected = econ.project_market_sku(kit)
    assert projected.sku == "6527;6;kt-1;td-190"
    assert projected.inferred_fields == ("target_defindex",)


@pytest.fixture
def strangifier() -> EconItem:
    return {
        "defindex": 20005,
        "market_hash_name": "Professor Speks Strangifier Chemistry Set Series #2",
        "descriptions": [
            {"value": "The following are the inputs that must be fulfilled."},
            {"value": "Bat x 1"},
            {"value": RECIPE_OUTPUT},
            {"value": "Professor Speks Strangifier"},
        ],
    }


def test_strangifier_sku_uses_verified_output_and_omits_ambiguous_ingredient(parser, strangifier):
    projection = parser.project_market_sku(strangifier)
    assert projection.sku == "20005;6;td-343;od-6522;oq-6"
    assert projection.inferred_fields == ("target_defindex", "output_defindex")
    assert projection.omitted_fields == ("crate_series", "recipe_inputs")
    with pytest.raises(SchemaLookupError, match="Ambiguous item name"):
        parser.parse_item(strangifier)


def test_strangifier_sku_requires_catalog_evidence_and_expected_output(parser, strangifier):
    strangifier["descriptions"][-1]["value"] = "Foppish Physician Strangifier"
    with pytest.raises(ParseError, match="Conflicting market SKU evidence"):
        parser.project_market_sku(strangifier)
    strangifier["descriptions"][-1]["value"] = "Professor Speks Strangifier"
    strangifier["market_hash_name"] = "Professor Speks Strangifier Chemistry Set Series #1"
    with pytest.raises(SchemaLookupError, match="No reviewed market SKU"):
        parser.project_market_sku(strangifier)
    strangifier["market_hash_name"] = "Professor Speks Strangifier Chemistry Set Series #2"
    parser.schema.recipe_outputs_by_target.clear()
    with pytest.raises(SchemaLookupError, match="No reviewed market SKU"):
        parser.project_market_sku(strangifier)


def test_collectors_chemistry_uses_separate_output_and_omits_ingredients(parser):
    recipe = {
        "actions": _action(20006),
        "market_hash_name": "Collector's Red-Tape Recorder Chemistry Set",
        "descriptions": [
            {"value": "The following are the inputs that must be fulfilled."},
            {"value": "The Red-Tape Recorder x 200"},
            {"value": RECIPE_OUTPUT},
            {"value": "Collector's Red-Tape Recorder"},
        ],
    }
    projection = parser.project_market_sku(recipe)
    assert projection.sku == "20006;6;od-810;oq-14"
    assert projection.inferred_fields == ("output_defindex",)
    assert projection.omitted_fields == ("recipe_inputs",)
    with pytest.raises(SchemaLookupError, match="Ambiguous item name"):
        parser.parse_item(recipe)
