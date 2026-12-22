from dataclasses import replace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from steamcall_tf2_identity import (
    SKU,
    Item,
    ItemCore,
    ItemExtra,
    ItemMeta,
    KeyParseError,
    Keys,
    RecipeInput,
    SpellRef,
    normalize_item,
)
from steamcall_tf2_identity.policies import POLICIES

uint = st.integers(0, 2**32 - 1)
optional = st.none() | uint
positive = st.integers(1, 2**32 - 1)
ingredients = st.builds(RecipeInput, uint, positive, optional, st.none() | st.integers(0, 3))
items = st.builds(
    Item,
    st.builds(
        ItemCore,
        uint,
        uint,
        craftable=st.booleans(),
        tradable=st.booleans(),
        australium=st.booleans(),
        festivized=st.booleans(),
        killstreak_tier=st.integers(0, 3),
        effect_id=optional,
        paintkit_id=optional,
        wear=st.none() | st.integers(1, 5),
        target_defindex=optional,
        output_defindex=optional,
        output_quality=optional,
        elevated_quality=st.none() | st.just(11) | uint,
        crate_series=optional,
    ),
    st.builds(
        ItemExtra,
        paint_id=optional,
        spells=st.lists(st.builds(SpellRef, uint, uint), max_size=5).map(tuple),
        strange_parts=st.lists(uint, max_size=5).map(tuple),
        sheen_id=optional,
        killstreaker_id=optional,
        craft_number=optional,
        uses_remaining=optional,
        recipe_inputs=st.lists(ingredients, max_size=5).map(tuple),
        quantity=positive,
    ),
)


@given(items)
def test_roundtrip_order_and_policy_idempotence(item):
    serialized = item.to_full_key()
    base, at, extras = serialized.partition("@")
    header = base.split(";")
    reordered = ";".join(header[:2] + header[:1:-1])
    if at:
        reordered += "@" + ";".join(reversed(extras.split(";")))
    assert Keys.parse(reordered) == item
    assert Keys.parse(reordered).to_full_key() == serialized
    for policy in POLICIES.values():
        normalized = normalize_item(item, policy)
        assert normalize_item(normalized, policy) == normalized


@given(items, positive)
def test_variant_tracks_identifying_traits_and_stays_independent_of_state(item, count):
    state = replace(
        item,
        core=replace(item.core, tradable=not item.core.tradable),
        extra=replace(item.extra, quantity=count, uses_remaining=0, craft_number=42),
        meta=ItemMeta(asset_id="sample-only", custom_name="sample text"),
    )
    assert state.to_variant_key() == item.to_variant_key()
    assert "sample" not in state.to_full_key()
    changed = replace(
        state, extra=replace(state.extra, sheen_id=0 if state.extra.sheen_id is None else None)
    )
    assert changed.to_variant_key() != state.to_variant_key()


@given(items, st.booleans())
def test_sku_loss_matches_the_format_contract(item, allow_craft_number):
    report = SKU.project(item, include_nonstandard=allow_craft_number)
    expected = {
        "elevated_quality": item.core.elevated_quality not in (None, 11),
        "spells": bool(item.extra.spells),
        "strange_parts": bool(item.extra.strange_parts),
        "craft_number": item.extra.craft_number is not None and not allow_craft_number,
        "uses_remaining": item.extra.uses_remaining is not None,
        "recipe_inputs": bool(item.extra.recipe_inputs),
        "quantity": item.extra.quantity != 1,
    }
    assert set(report.omitted_fields) == {field for field, omitted in expected.items() if omitted}


@given(ingredients)
def test_repeated_ingredients_preserve_multiplicity(ingredient):
    item = Item(ItemCore(18, 6), ItemExtra(recipe_inputs=(ingredient,) * 128))
    key = item.to_full_key()
    assert len(key) < 16384
    assert key.count(",") == 127
    assert Keys.parse(key).extra.recipe_inputs == (ingredient,) * 128
    with pytest.raises(KeyParseError):
        Keys.parse(key + "," + key.split(",")[-1])
