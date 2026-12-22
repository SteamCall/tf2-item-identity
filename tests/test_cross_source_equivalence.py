from __future__ import annotations

from steamcall_tf2_identity import BptfParser, EconParser, NameFormatter, TF2APIParser, TF2GCParser


def test_cross_source_equivalence_for_basic_key(sample_schema) -> None:
    econ_item = EconParser(sample_schema).parse_item(
        {
            "appid": 440,
            "assetid": "econ-key",
            "tradable": True,
            "market_hash_name": "Mann Co. Supply Crate Key",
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
