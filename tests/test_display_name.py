from __future__ import annotations

import pytest

from steamcall_tf2_identity import (
    DisplayNameParser,
    DisplayNameParseResult,
    display_name_to_base_key,
    display_name_to_full_key,
    display_name_to_sku,
    parse_display_name,
    parse_display_name_result,
)
from steamcall_tf2_identity.errors import ParseError
from steamcall_tf2_identity.providers import SchemaItem


def test_display_name_parser_parses_formatter_emitted_tool_names(sample_schema) -> None:
    parser = DisplayNameParser(sample_schema)

    kit = parser.parse_item("Professional Killstreak Iron Curtain Kit")
    fabricator = parser.parse_item("Professional Killstreak Iron Curtain Kit Fabricator")
    chemistry = parser.parse_item("Collector's Battalion's Backup Chemistry Set")
    unusualifier = parser.parse_item("Taunt: Kazotsky Kick Unusualifier")

    assert kit.to_sku() == "6526;6;kt-3;td-298"
    assert fabricator.to_sku() == "20003;6;kt-3;td-298;od-6526;oq-6"
    assert chemistry.to_sku() == "20006;6;od-226;oq-14"
    assert unusualifier.to_sku() == "9258;5;td-1157"


def test_display_name_parser_parses_live_style_names_lossily(sample_schema) -> None:
    sample_schema.schema_items[30874] = SchemaItem(
        defindex=30874,
        item_name="Archer's Sterling",
        item_quality=5,
    )
    sample_schema.defindexes_by_name["archer's sterling"] = 30874
    sample_schema.effects_by_name["serenus lumen"] = 173
    sample_schema.effects_by_id[173] = "Serenus Lumen"
    sample_schema.paints_by_name["operator's overalls"] = 5060
    sample_schema.paints_by_id[5060] = "Operator's Overalls"
    parser = DisplayNameParser(sample_schema)

    item = parser.parse_item("Serenus Lumen Archer's Sterling")

    assert item.to_sku() == "30874;5;u173"
    assert item.meta.source == "name"


def test_display_name_parser_parse_result_and_helpers(sample_schema) -> None:
    name = "Festivized Frozen Aurora Rocket Launcher (Battle Scarred)"

    item = parse_display_name(name, sample_schema)
    result = parse_display_name_result(name, sample_schema)

    assert isinstance(result, DisplayNameParseResult)
    assert result.item == item
    assert result.lossy is True
    assert result.normalized_name == name
    assert display_name_to_sku(name, sample_schema) == "18;15;w5;pk279;festive"
    assert display_name_to_base_key(name, sample_schema) == item.to_base_key()
    assert display_name_to_full_key(name, sample_schema) == item.to_full_key()


def test_display_name_parser_rejects_empty_strings(sample_schema) -> None:
    parser = DisplayNameParser(sample_schema)

    with pytest.raises(ParseError):
        parser.parse_result("   ")
