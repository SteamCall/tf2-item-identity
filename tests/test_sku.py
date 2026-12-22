from __future__ import annotations

from steamcall_tf2_identity import SKU, Item, ItemCore, ItemExtra


def test_sku_to_string_basic() -> None:
    item = Item(core=ItemCore(defindex=5021, quality=6))
    assert SKU.to_string(item) == "5021;6"


def test_sku_to_string_australium_killstreak() -> None:
    item = Item(core=ItemCore(defindex=211, quality=11, australium=True, killstreak_tier=3))
    assert SKU.to_string(item) == "211;11;australium;kt-3"


def test_sku_to_string_professional_and_painted_unusual() -> None:
    prof = Item(
        core=ItemCore(defindex=161, quality=6, killstreak_tier=3),
        extra=ItemExtra(sheen_id=1, killstreaker_id=2005),
    )
    painted = Item(
        core=ItemCore(defindex=378, quality=5, effect_id=13),
        extra=ItemExtra(paint_id=16738740),
    )

    assert SKU.to_string(prof) == "161;6;kt-3;ks-1;ke-2005"
    assert SKU.to_string(painted) == "378;5;u13;p16738740"


def test_sku_to_string_red_rock_roscoe_and_nonstandard_craft_number() -> None:
    item = Item(core=ItemCore(defindex=15013, quality=15, wear=1, paintkit_id=0))
    with_craft = Item(
        core=ItemCore(defindex=18, quality=6),
        extra=ItemExtra(craft_number=42),
    )

    assert SKU.to_string(item) == "15013;15;w1;pk0"
    assert SKU.to_string(with_craft, include_nonstandard=True) == "18;6;n42"


def test_sku_from_string_roundtrip() -> None:
    sku = "205;11;u702;p5051;w5;pk279;strange;kt-3;ks-1;ke-2005;td-206;festive;c55;od-6526;oq-6"

    item = SKU.from_string(sku, strict=True)

    assert item.core.defindex == 205
    assert item.core.quality == 11
    assert item.core.effect_id == 702
    assert item.extra.paint_id == 5051
    assert item.core.wear == 5
    assert item.core.paintkit_id == 279
    assert item.core.elevated_quality == 11
    assert item.core.killstreak_tier == 3
    assert item.extra.sheen_id == 1
    assert item.extra.killstreaker_id == 2005
    assert item.core.target_defindex == 206
    assert item.core.festivized is True
    assert item.core.crate_series == 55
    assert item.core.output_defindex == 6526
    assert item.core.output_quality == 6
    assert SKU.to_string(item) == sku
