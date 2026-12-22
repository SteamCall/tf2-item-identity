import json
import random
from pathlib import Path

import pytest

from steamcall_tf2_identity import (
    SKU,
    BptfParser,
    Item,
    ItemCore,
    ItemExtra,
    KeyParseError,
    Keys,
    NullSchemaProvider,
    ParseError,
    SteamInventoryParser,
    TF2GCParser,
)

VECTORS = json.loads((Path(__file__).parents[1] / "spec/vectors.json").read_text("utf8"))


@pytest.mark.parametrize("case", VECTORS, ids=lambda c: c["id"])
def test_vectors(case):
    if "error" in case:
        with pytest.raises(KeyParseError):
            Keys.parse(case["input"])
        return
    item = Keys.parse(case["input"])
    assert item.to_full_key() == case["canonical"]
    assert item.to_variant_key() == case["variant"]
    assert item.to_match_key("tf2_variant@1") == case["variant"]
    assert item.to_sku() == case["sku"]
    if "sku_omissions" in case:
        assert SKU.project(item).omitted_fields == tuple(case["sku_omissions"])


@pytest.mark.parametrize(
    "payload",
    [
        "",
        "a;6",
        "0;",
        "1;2@",
        "1;2;;a",
        "1;2;nt;nt",
        "1;2;kt-4",
        "1;2;w6",
        "1;2;w0",
        "1;2@ur-3;ut-2",
        "1;2@ri-x~1~0~x",
        "1;2@ri-1~2~1",
        "1;2@ri-1~2~1~9",
        "1;2@sp-1.1,",
        "1;2@pt-2,,1",
        "1;2@pt-",
        "1;2@sp-1.x",
        "1;2@ri-",
        "1;2#primary",
        "1;2@pt-" + ",".join(["3"] * 129),
        "1;2@q-" + "8" * 16384,
        "1;2@p-4294967296",
        "1;2@ks-1@",
        "1;2@sp-.2",
        "1;2@sp-1.2.3",
        "-1;6",
        "1;6\n",
        "1;６",
        "1;2@q-1_0",
    ],
)
def test_bad_keys(payload):
    with pytest.raises(KeyParseError):
        Keys.parse("i1:" + payload)


@pytest.mark.parametrize(
    "text",
    [
        "-1;-1",
        "205;6;kt-1;kt-2",
        "205;6;unknown",
        "205;6;u1;u2",
        "205;6@q-3",
        "205;6;",
        "205;6;ks-1;ks-2",
    ],
)
def test_strict_sku(text):
    with pytest.raises(ParseError):
        SKU.from_string(text)


@pytest.mark.parametrize(
    "bad",
    [
        {"quantity": 0},
        {"quantity": 1.3},
        {"tradable": "false"},
        {"defindex": True},
        {"unknown": 42},
        {"paint_id": -2},
        {"spells": [3]},
    ],
)
def test_invalid_mapping(bad):
    with pytest.raises(ValueError):
        Item.from_flat_dict({"defindex": 1, "quality": 6, **bad})


def test_loss_is_explicit():
    item = Keys.parse("i1:205;11;eq-5@pt-3,2;cn-42;q-5")
    report = SKU.project(item)
    assert report.sku == "205;11"
    assert report.omitted_fields == (
        "elevated_quality",
        "strange_parts",
        "craft_number",
        "quantity",
    )
    assert "craft_number" not in SKU.project(item, include_nonstandard=True).omitted_fields


def test_recipes_preserve_multiplicity():
    x = Keys.parse("i1:205;11@ri-1~1~2~x,1~1~2~x")
    assert len(x.extra.recipe_inputs) == 2
    assert x.to_variant_key() != Keys.parse("i1:205;11@ri-1~1~2~x").to_variant_key()


def test_inventory_checks_scope_and_conflicting_descriptions():
    parser = SteamInventoryParser(NullSchemaProvider())
    d = {"classid": "1", "instanceid": "1"}
    for record in (
        {"assets": [dict(d, appid=730)]},
        {"descriptions": [d, dict(d, name="X")]},
        {"success": 0},
    ):
        with pytest.raises(ValueError):
            parser.extract(record)


def test_gc_buffer_and_truncated_binary():
    decode = TF2GCParser._decode_recipe_component
    assert decode({"type": "Buffer", "data": [8, 18]}) == {"defIndex": 18}
    for b in (b"\x80", b"\x80" * 11, b"\x22\x05a"):
        with pytest.raises(ValueError):
            decode(b)


def test_downstream_payload_coercion():
    for field in ({"tradable": "false"}, {"quantity": 0.5}):
        with pytest.raises(ValueError):
            BptfParser(NullSchemaProvider()).parse_item(
                {"defindex": 18, "quality": {"id": 6}, **field}
            )


def test_deterministic_generated_roundtrips():
    rng = random.Random(440)
    for _ in range(1000):
        i = Item(
            ItemCore(rng.randrange(65536), rng.randrange(16), killstreak_tier=rng.randrange(4)),
            ItemExtra(
                paint_id=rng.randrange(2**32),
                quantity=rng.randrange(1, 500),
                strange_parts=tuple(rng.choices(range(100), k=7)),
            ),
        )
        assert Keys.parse(i.to_full_key()) == i
        assert Keys.parse(i.to_variant_key()).to_variant_key() == i.to_variant_key()
        for bad in ("@@", ";?", "@q-1;"):
            with pytest.raises(KeyParseError):
                Keys.parse(i.to_full_key() + bad)


def test_batch_cache_is_local_and_preserves_input_order():
    keys = ["i1:5021;6", "i1:205;6", "i1:5021;6"]
    first = list(Keys.iter_parse(keys))
    assert first[0] is first[2]
    assert first[0] is not next(Keys.iter_parse(keys))
    assert [i.to_full_key() for i in Keys.iter_parse(keys, cache_size=0)] == keys
    with pytest.raises(ValueError):
        list(Keys.iter_parse(keys, cache_size=4097))
    with pytest.raises(KeyParseError):
        list(Keys.iter_parse([*keys, "invalid"]))


def test_batch_cache_eviction_and_long_key_bypass():
    a = "i1:5021;6"
    b = "i1:205;6"
    long = "i1:205;6@ri-" + ",".join(["4294967295~6~1~0"] * 40)
    first, repeated, _, evicted, one, two = Keys.iter_parse([a, a, b, a, long, long], cache_size=1)
    assert first is repeated
    assert first == evicted and first is not evicted
    assert one == two and one is not two
