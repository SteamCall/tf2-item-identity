from __future__ import annotations

from steamcall_tf2_identity import SKU, Item, ItemCore, ItemExtra, Keys, NameFormatter


def test_name_formatter_basic(sample_schema) -> None:
    formatter = NameFormatter(sample_schema)
    item = Item(core=ItemCore(defindex=5021, quality=6))
    assert formatter.format_name(item) == "Mann Co. Supply Crate Key"


def test_name_formatter_rich_item(sample_schema) -> None:
    formatter = NameFormatter(sample_schema)
    item = Item(
        core=ItemCore(
            defindex=205,
            quality=11,
            australium=True,
            festivized=True,
            killstreak_tier=3,
            effect_id=702,
            paintkit_id=279,
            wear=5,
            elevated_quality=11,
        ),
        extra=ItemExtra(sheen_id=1, killstreaker_id=2005),
    )

    assert formatter.format_name(item) == (
        "Strange Isotope Festivized Professional Killstreak Australium "
        "Frozen Aurora Rocket Launcher (Battle Scarred)"
    )


def test_name_formatter_from_sku_and_key(sample_schema) -> None:
    formatter = NameFormatter(sample_schema)
    item = Item(
        core=ItemCore(
            defindex=205,
            quality=11,
            effect_id=702,
            paintkit_id=279,
            wear=5,
            killstreak_tier=3,
            festivized=True,
            australium=True,
            elevated_quality=11,
        )
    )
    sku = SKU.to_string(item)
    key = Keys.to_base_key(item)

    assert (
        formatter.format_sku(sku)
        == "Strange Isotope Festivized Professional Killstreak Australium "
        "Frozen Aurora Rocket Launcher (Battle Scarred)"
    )
    assert (
        formatter.format_key(key)
        == "Strange Isotope Festivized Professional Killstreak Australium "
        "Frozen Aurora Rocket Launcher (Battle Scarred)"
    )


def test_name_formatter_tool_family_names(sample_schema) -> None:
    formatter = NameFormatter(sample_schema)

    killstreak_kit = Item(
        core=ItemCore(defindex=6526, quality=6, target_defindex=298),
    )
    fabricator = Item(
        core=ItemCore(
            defindex=20003,
            quality=6,
            target_defindex=298,
            output_defindex=6526,
            output_quality=6,
        ),
    )
    strangifier_chemistry = Item(
        core=ItemCore(
            defindex=20005,
            quality=6,
            target_defindex=61,
            output_defindex=6522,
            output_quality=6,
        ),
    )
    unusualifier = Item(
        core=ItemCore(defindex=9258, quality=5, target_defindex=1157),
    )

    assert formatter.format_name(killstreak_kit) == "Professional Killstreak Iron Curtain Kit"
    assert (
        formatter.format_name(fabricator) == "Professional Killstreak Iron Curtain Kit Fabricator"
    )
    assert formatter.format_name(strangifier_chemistry) == "Ambassador Strangifier Chemistry Set"
    assert formatter.format_name(unusualifier) == "Taunt: Kazotsky Kick Unusualifier"
