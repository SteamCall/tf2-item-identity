from __future__ import annotations

from steamcall_tf2_identity import Item, ItemCore, ItemExtra, ItemMeta, Keys, RecipeInput, SpellRef


def _sample_item() -> Item:
    return Item(
        core=ItemCore(
            defindex=205,
            quality=11,
            effect_id=702,
            paintkit_id=279,
            wear=5,
            killstreak_tier=3,
            elevated_quality=11,
            target_defindex=206,
            festivized=True,
            australium=True,
            crate_series=55,
            output_defindex=6526,
            output_quality=6,
        ),
        extra=ItemExtra(
            paint_id=5051,
            sheen_id=1,
            killstreaker_id=2005,
            spells=(SpellRef(1004, 1), SpellRef(1009, 1)),
            strange_parts=(6060, 6061),
            craft_number=42,
            uses_remaining=3,
            uses_total=10,
            recipe_inputs=(RecipeInput(defindex=43, quality=6, quantity=1),),
        ),
        meta=ItemMeta(asset_id="asset-1"),
    )


def test_base_key_and_full_key_roundtrip() -> None:
    item = _sample_item()

    base_key = item.to_base_key()
    full_key = item.to_full_key()

    assert base_key == "i1:205;11;u702;a;pk279;w5;kt-3;eq-11;td-206;f;c55;od-6526;oq-6"
    assert (
        full_key == "i1:205;11;u702;a;pk279;w5;kt-3;eq-11;td-206;f;c55;od-6526;oq-6"
        "@p-5051;ks-1;ke-2005;sp-1004.1,1009.1;pt-6060,6061;cn-42;ur-3;ut-10;ri-43~6~1~x"
    )
    assert Keys.parse(full_key) == Item(core=item.core, extra=item.extra)


def test_match_key_policies() -> None:
    item = _sample_item()

    pricing_key = item.to_match_key("pricing")
    full_trade_key = item.to_match_key("full_trade")
    exact_instance_key = item.to_match_key("exact_instance")

    assert pricing_key == item.to_base_key()
    assert full_trade_key == item.to_full_key()
    assert exact_instance_key.endswith("#a-asset-1")
