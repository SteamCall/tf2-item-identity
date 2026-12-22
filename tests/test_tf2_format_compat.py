from __future__ import annotations

import pytest

from steamcall_tf2_identity import SKU, Item, ItemCore, ItemExtra, Keys, RecipeInput, SpellRef
from steamcall_tf2_identity.errors import ParseError


@pytest.mark.parametrize(
    ("item", "expected"),
    [
        (Item(core=ItemCore(defindex=5021, quality=6)), "5021;6"),
        (
            Item(core=ItemCore(defindex=211, quality=11, australium=True, killstreak_tier=3)),
            "211;11;australium;kt-3",
        ),
        (
            Item(
                core=ItemCore(defindex=161, quality=6, killstreak_tier=3),
                extra=ItemExtra(sheen_id=1, killstreaker_id=2005),
            ),
            "161;6;kt-3;ks-1;ke-2005",
        ),
        (
            Item(
                core=ItemCore(defindex=378, quality=5, effect_id=13),
                extra=ItemExtra(paint_id=16738740),
            ),
            "378;5;u13;p16738740",
        ),
        (
            Item(core=ItemCore(defindex=15013, quality=15, wear=1, paintkit_id=0)),
            "15013;15;w1;pk0",
        ),
    ],
)
def test_sku_examples_match_tf2_format_reference_cases(item: Item, expected: str) -> None:
    assert SKU.to_string(item) == expected
    assert SKU.to_string(SKU.from_string(expected, strict=True)) == expected


def test_required_sku_attributes_roundtrip_from_tf2_format_reference_case() -> None:
    item = Item(
        core=ItemCore(
            defindex=1,
            quality=1,
            craftable=False,
            tradable=False,
            australium=True,
            festivized=True,
            effect_id=1,
            paintkit_id=1,
            wear=1,
            killstreak_tier=1,
            target_defindex=1,
            output_defindex=1,
            output_quality=1,
            elevated_quality=11,
            crate_series=1,
        ),
        extra=ItemExtra(
            paint_id=1,
            sheen_id=1,
            killstreaker_id=1,
        ),
    )

    parsed = SKU.from_string(item.to_sku(), strict=True)

    assert parsed == item


def test_sku_drops_non_sku_fields_like_tf2_format_reference_case() -> None:
    item = Item(
        core=ItemCore(defindex=1, quality=1),
        extra=ItemExtra(
            strange_parts=(1, 2, 3),
            spells=(SpellRef(1, 1), SpellRef(2, 2)),
            recipe_inputs=(RecipeInput(quality=1, quantity=1),),
            quantity=5,
        ),
    )

    parsed = SKU.from_string(item.to_sku(), strict=True)

    assert parsed.core.defindex == item.core.defindex
    assert parsed.core.quality == item.core.quality
    assert parsed.extra.strange_parts == ()
    assert parsed.extra.spells == ()
    assert parsed.extra.recipe_inputs == ()
    assert parsed.extra.quantity == 1


def test_invalid_garbage_sku_is_rejected_by_design() -> None:
    with pytest.raises(ParseError):
        SKU.from_string(r"""Pe]XD'h(k2lU~{wtVp//CE&;?fz'R@N3}FAQv~D;JOn&B]"Ay$""")


def test_internal_keys_extend_beyond_tf2_format_sku_scope() -> None:
    item = Item(
        core=ItemCore(defindex=1, quality=1),
        extra=ItemExtra(
            strange_parts=(1, 2, 3),
            spells=(SpellRef(1, 1), SpellRef(2, 2)),
            recipe_inputs=(RecipeInput(quality=1, quantity=1),),
        ),
    )

    full_key = Keys.to_full_key(item)

    assert full_key == "i1:1;1@sp-1.1,2.2;pt-1,2,3;ri-x~1~1~x"
    assert Keys.parse(full_key) == item
    assert Keys.to_sku(full_key) == "1;1"
