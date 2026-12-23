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


@pytest.fixture
def parser():
    return EconParser(
        MemorySchemaProvider(
            schema_items={
                0: SchemaItem(0, "Bat", item_quality=0),
                17: SchemaItem(17, "Syringe Gun", item_quality=0),
                160: SchemaItem(160, "Lugermorph"),
                190: SchemaItem(190, "Bat"),
                204: SchemaItem(204, "Syringe Gun"),
                294: SchemaItem(294, "Lugermorph", item_quality=1),
                1: SchemaItem(1, "Sample Robot Part"),
            },
            sheens_by_name={"Hot Rod": 7},
            killstreakers_by_name={"Tornado": 2004},
        )
    )


@pytest.fixture
def fabricator() -> EconItem:
    return {
        "market_hash_name": "Specialized Killstreak Syringe Gun Kit Fabricator",
        "actions": [
            {
                "name": "Item Wiki Page...",
                "link": "http://wiki.teamfortress.com/scripts/itemredirect.php?id=20002",
            },
        ],
        "descriptions": [
            {
                "value": (
                    "You will receive all of the following outputs once all of the inputs are fulfilled."
                ),
            },
            {"value": "Specialized Killstreak Syringe Gun Kit"},
            {"value": "This is a limited use item. Uses: 1"},
        ],
    }


@pytest.fixture
def professional_fabricator(fabricator) -> EconItem:
    fabricator["market_hash_name"] = "Professional Killstreak Syringe Gun Kit Fabricator"
    fabricator["actions"][0]["link"] = fabricator["actions"][0]["link"].replace("20002", "20003")
    fabricator["descriptions"][1]["value"] = "Professional Killstreak Syringe Gun Kit"
    fabricator["descriptions"].append({"value": "(Killstreaker: Tornado, Sheen: Hot Rod)"})
    return fabricator


def test_fabricator_sku_projects_the_market_target_but_iik_remains_ambiguous(parser, fabricator):
    projection = parser.project_fabricator_sku(fabricator)
    assert projection.sku == "20002;6;kt-2;td-204;od-6523;oq-6"
    assert projection.inferred_fields == ("target_defindex",)
    assert projection.omitted_fields == ("uses_remaining",)
    with pytest.raises(SchemaLookupError, match="Ambiguous item name"):
        parser.parse_item(fabricator)


@pytest.mark.parametrize("weapon,target", [("Syringe Gun", 204), ("Lugermorph", 160)])
def test_professional_fabricator_sku_uses_the_professional_output(
    parser, professional_fabricator, weapon, target
):
    professional_fabricator["market_hash_name"] = f"Professional Killstreak {weapon} Kit Fabricator"
    professional_fabricator["descriptions"][1]["value"] = f"Professional Killstreak {weapon} Kit"
    projected = parser.project_fabricator_sku(professional_fabricator)
    assert projected.sku == f"20003;6;kt-3;td-{target};od-6526;oq-6"
    assert projected.inferred_fields == ("target_defindex",)
    assert projected.omitted_fields == ("sheen_id", "killstreaker_id", "uses_remaining")
    with pytest.raises(SchemaLookupError, match="Ambiguous item name"):
        parser.parse_item(professional_fabricator)


def test_professional_fabricator_rejects_specialized_shell_and_output(
    parser, professional_fabricator
):
    action = professional_fabricator["actions"][0]
    professional_link = action["link"]
    action["link"] = professional_link.replace("20003", "20002")
    with pytest.raises(ParseError, match="Expected the Professional Fabricator definition"):
        parser.project_fabricator_sku(professional_fabricator)
    action["link"] = professional_link
    professional_fabricator["descriptions"][1]["value"] = "Specialized Killstreak Syringe Gun Kit"
    with pytest.raises(ParseError, match="Conflicting Fabricator recipe evidence"):
        parser.project_fabricator_sku(professional_fabricator)


def test_professional_fabricator_rejects_an_unreviewed_target(parser, professional_fabricator):
    professional_fabricator["market_hash_name"] = "Professional Killstreak Original Kit Fabricator"
    professional_fabricator["descriptions"][1]["value"] = "Professional Killstreak Original Kit"
    with pytest.raises(SchemaLookupError, match="No market SKU target"):
        parser.project_fabricator_sku(professional_fabricator)


def test_fabricator_projection_does_not_replace_a_resolved_iik_target(fabricator):
    parser = EconParser(
        MemorySchemaProvider(
            schema_items={17: SchemaItem(17, "Syringe Gun", item_quality=0)},
            sheens_by_name={"Hot Rod": 7},
        )
    )
    fabricator["descriptions"].append({"value": "(Sheen: Hot Rod)"})
    exact = "i1:20002;6;kt-2;td-17;od-6523;oq-6@ks-7;ur-1"
    assert parser.parse_item(fabricator).to_full_key() == exact
    projected = parser.project_fabricator_sku(fabricator)
    assert projected.sku == "20002;6;kt-2;td-204;od-6523;oq-6"
    assert projected.inferred_fields == ("target_defindex",)
    assert projected.omitted_fields == ("sheen_id", "uses_remaining")
    assert parser.parse_item(fabricator).to_full_key() == exact


def test_inventory_projection_preserves_eligibility_and_reports_omissions(parser, fabricator):
    inventory = SteamInventoryParser(parser.schema)
    description = {
        **fabricator,
        "classid": "1",
        "instanceid": "0",
        "tradable": 0,
        "descriptions": [
            {"value": "The following are the inputs that must be fulfilled."},
            {"value": "Sample Robot Part x 2"},
            *fabricator["descriptions"],
            {"value": "(Sheen: Hot Rod)"},
            {"value": "( Not Usable in Crafting )"},
        ],
    }
    page = {
        "assets": [{"classid": "1", "instanceid": "0", "assetid": "2", "amount": "2"}],
        "descriptions": [description],
    }
    (record,) = inventory.iter_econ_items(page)
    projected = inventory.econ_parser.project_fabricator_sku(record)
    assert projected.sku == "20002;6;uncraftable;untradable;kt-2;td-204;od-6523;oq-6"
    assert projected.omitted_fields == ("sheen_id", "uses_remaining", "recipe_inputs", "quantity")
    with pytest.raises(SchemaLookupError, match="Ambiguous item name"):
        inventory.parse_item(page)


@pytest.mark.parametrize("weapon", ["Original", "Professional Killstreak Bat"])
def test_fabricator_sku_rejects_names_outside_the_reviewed_mapping(parser, fabricator, weapon):
    fabricator["market_hash_name"] = f"Specialized Killstreak {weapon} Kit Fabricator"
    fabricator["name"] = "Specialized Killstreak Syringe Gun Kit Fabricator"
    if weapon == "Professional Killstreak Bat":
        fabricator["actions"][0]["link"] = fabricator["actions"][0]["link"].replace(
            "20002", "20003"
        )
        fabricator["descriptions"][1]["value"] = "Professional Killstreak Bat Kit"
        with pytest.raises(SchemaLookupError, match="Ambiguous item name"):
            parser.parse_item(fabricator)
    with pytest.raises(SchemaLookupError, match="No market SKU target"):
        parser.project_fabricator_sku(fabricator)


def test_fabricator_sku_requires_a_matching_numeric_shell(parser, fabricator):
    actions = fabricator.pop("actions")
    with pytest.raises(ParseError, match="Expected the Specialized Fabricator definition"):
        parser.project_fabricator_sku(fabricator)
    fabricator["defindex"] = 20002
    assert parser.project_fabricator_sku(fabricator).sku == "20002;6;kt-2;td-204;od-6523;oq-6"
    fabricator["defindex"] = 20003
    with pytest.raises(ParseError, match="Expected the Specialized Fabricator definition"):
        parser.project_fabricator_sku(fabricator)
    fabricator["actions"] = actions
    with pytest.raises(ParseError, match="Conflicting defindex"):
        parser.project_fabricator_sku(fabricator)


@pytest.mark.parametrize(
    "output", ["Specialized Killstreak Bat Kit", "Professional Killstreak Syringe Gun Kit"]
)
def test_fabricator_sku_rejects_conflicting_official_outputs(parser, fabricator, output):
    fabricator["descriptions"][1]["value"] = output
    with pytest.raises(ParseError, match="Conflicting Fabricator recipe evidence"):
        parser.project_fabricator_sku(fabricator)


def test_fabricator_sku_ignores_player_supplied_output_text(parser, fabricator):
    fabricator["descriptions"][1]["type"] = "usertext"
    with pytest.raises(ParseError, match="Conflicting Fabricator recipe evidence"):
        parser.project_fabricator_sku(fabricator)
