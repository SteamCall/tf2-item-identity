import pytest

import steamcall_tf2_identity as api
from steamcall_tf2_identity import (
    Item,
    ItemCore,
    ItemMeta,
    ItemsGameAttribute,
    ItemsGameItem,
    KeyParseError,
    Keys,
    MatchPolicy,
    MemorySchemaProvider,
    NullSchemaProvider,
    RecipeInput,
    TF2APIParser,
    TF2GCParser,
    normalize_item,
)


def test_public_imports():
    assert len(set(api.__all__)) == len(api.__all__)
    for name in api.__all__:
        assert getattr(api, name) is not None


@pytest.mark.parametrize("ref", [None, "", "a#b", "x" * 129, "x\n"])
def test_require_asset(ref):
    item = Item(ItemCore(18, 6), meta=ItemMeta(asset_id=ref))
    with pytest.raises(KeyParseError):
        item.to_match_key("exact_instance")
    assert item.to_match_key("pricing") == "i1:18;6"


def test_text_stays_out_of_public_keys():
    item = Item(ItemCore(18, 6), meta=ItemMeta(asset_id="a", custom_name="test"))
    policy = MatchPolicy(include_custom_text=True)
    assert normalize_item(item, policy).meta.custom_name == "test"
    assert item.to_match_key(policy) == "i1:18;6"
    with pytest.raises(KeyParseError):
        Keys.parse(item.to_match_key("exact_instance"))


@pytest.mark.parametrize(
    "values",
    [
        {"include_asset_id": 1},
        {"include_paint": "false"},
        {"low_craft_max": True},
        {"low_craft_max": -1},
        {"low_craft_max": 2**32},
    ],
)
def test_invalid_policy(values):
    with pytest.raises(ValueError):
        MatchPolicy(**values)


def test_item_components():
    with pytest.raises(ValueError):
        Item(ItemCore(18, 6), extra=None)


def test_recipe_order():
    parts = [RecipeInput(6, 1), RecipeInput(6, 1, 1, 1), RecipeInput(6, 1, 1)]
    assert sorted(parts) == [parts[2], parts[1], parts[0]]


@pytest.mark.parametrize(
    "fields",
    [
        {"flag_cannot_trade": "false"},
        {"flag_cannot_craft": 2},
        {"defindex": 1.5},
        {"attributes": [{"defindex": 2000, "is_output": "0"}]},
        {"attributes": [{"defindex": 2000, "quantity": 0}]},
        {"attributes": [{"defindex": 2000, "quantity": 1.5}]},
    ],
)
def test_api_invalid(fields):
    with pytest.raises(ValueError):
        TF2APIParser(NullSchemaProvider()).parse_item(
            {"id": 1, "defindex": 18, "quality": 6, **fields}
        )


@pytest.mark.parametrize("is_output", [True, False])
def test_nested_recipe_cannot_disappear_from_an_input_or_output(is_output):
    parser = TF2APIParser(NullSchemaProvider())
    recipe = {
        "defindex": 2000,
        "itemdef": 52,
        "is_output": is_output,
        "attributes": [{"defindex": 2001, "itemdef": 18}],
    }
    raw = {"id": 1, "defindex": 18, "quality": 6, "attributes": [recipe]}
    with pytest.raises(ValueError, match="Nested recipe"):
        parser.parse_item(raw)


def test_gc_lot_is_not_a_use_limit():
    schema = MemorySchemaProvider(
        items_game_items={
            18: ItemsGameItem(
                "Example", attributes={"unlimited quantity": ItemsGameAttribute("unlimited", "1")}
            )
        }
    )
    item = TF2GCParser(schema).parse_item({"id": "1", "def_index": 18, "quality": 6, "quantity": 7})
    assert item.extra.quantity == 7


def test_legacy_parser_imports():
    from steamcall_tf2_identity.parsers.base import BaseParser, ContextT, ExtractedT, RawT

    assert BaseParser[RawT, ExtractedT, ContextT]
    assert issubclass(TF2APIParser, BaseParser)
