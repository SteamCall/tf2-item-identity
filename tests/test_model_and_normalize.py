from __future__ import annotations

from steamcall_tf2_identity import (
    BOT_MATCH,
    EXACT_INSTANCE,
    FULL_TRADE,
    Item,
    ItemCore,
    ItemExtra,
    ItemMeta,
    RecipeInput,
    SpellRef,
    normalize_item,
)


def test_item_structural_normalization_sorts_and_dedupes() -> None:
    item = Item(
        core=ItemCore(defindex=205, quality=11),
        extra=ItemExtra(
            spells=(SpellRef(1009, 1), SpellRef(1004, 1), SpellRef(1009, 1)),
            strange_parts=(6061, 6060, 6061),
            recipe_inputs=(
                RecipeInput(quality=6, quantity=2, defindex=61),
                RecipeInput(quality=6, quantity=1, defindex=43),
            ),
        ),
    )

    assert item.extra.spells == (SpellRef(1004, 1), SpellRef(1009, 1))
    assert item.extra.strange_parts == (6060, 6061)
    assert item.extra.recipe_inputs == (
        RecipeInput(quality=6, quantity=1, defindex=43),
        RecipeInput(quality=6, quantity=2, defindex=61),
    )


def test_item_roundtrip_flat_dict() -> None:
    original = Item(
        core=ItemCore(
            defindex=205,
            quality=11,
            australium=True,
            festivized=True,
            killstreak_tier=3,
            effect_id=702,
            paintkit_id=279,
            wear=5,
            target_defindex=206,
            output_defindex=6526,
            output_quality=6,
            elevated_quality=11,
            crate_series=55,
        ),
        extra=ItemExtra(
            paint_id=5051,
            spells=(SpellRef(1004, 1), SpellRef(1009, 1)),
            strange_parts=(6060, 6061),
            sheen_id=1,
            killstreaker_id=2005,
            craft_number=42,
            uses_remaining=5,
            uses_total=25,
            recipe_inputs=(RecipeInput(defindex=43, quality=6, quantity=1),),
            quantity=2,
        ),
        meta=ItemMeta(asset_id="123", level=5, source="test"),
    )

    restored = Item.from_flat_dict(original.to_flat_dict())

    assert restored == original


def test_normalize_bot_match_drops_high_craft_but_keeps_bot_relevant_premiums() -> None:
    item = Item(
        core=ItemCore(defindex=205, quality=11),
        extra=ItemExtra(
            paint_id=5051,
            sheen_id=1,
            killstreaker_id=2005,
            craft_number=250,
        ),
    )

    normalized = normalize_item(item, BOT_MATCH)

    assert normalized.extra.paint_id == 5051
    assert normalized.extra.sheen_id == 1
    assert normalized.extra.killstreaker_id == 2005
    assert normalized.extra.craft_number is None


def test_normalize_full_trade_and_exact_instance_keep_expected_state() -> None:
    item = Item(
        core=ItemCore(defindex=205, quality=11),
        extra=ItemExtra(
            paint_id=5051,
            spells=(SpellRef(1009, 1),),
            strange_parts=(6060,),
            sheen_id=1,
            killstreaker_id=2005,
            craft_number=42,
            uses_remaining=3,
            uses_total=10,
            recipe_inputs=(RecipeInput(defindex=43, quality=6, quantity=1),),
        ),
        meta=ItemMeta(asset_id="765", custom_name="Hi"),
    )

    full_trade = normalize_item(item, FULL_TRADE)
    exact_instance = normalize_item(item, EXACT_INSTANCE)

    assert full_trade.extra.recipe_inputs == (RecipeInput(defindex=43, quality=6, quantity=1),)
    assert full_trade.meta.asset_id is None
    assert exact_instance.meta.asset_id == "765"
