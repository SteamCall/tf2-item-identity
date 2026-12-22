# SteamCall TF2 Identity

Turn TF2 items into stable strings, compare variants and see what a SKU leaves out.
Python 3.12+, typed, MIT, zero runtime dependencies. Works offline without an API key.

**Release candidate 1.0.0rc1** | [v1 compatibility](docs/compatibility.md) | [IIK v1 reference](docs/iik-v1.md) | [Integration guide](docs/integration.md) | [Examples](examples/quickstart.py) | [Contributing](CONTRIBUTING.md)

## Your first item

From a local checkout, in an activated virtual environment, run `python -m pip install .`.
For an offline installation use `python -m pip install --no-index --no-deps dist/steamcall_tf2_identity-1.0.0rc1-py3-none-any.whl`
after building the package. Run `python examples/quickstart.py` to check the installation.

```python
from steamcall_tf2_identity import Keys, SKU

lot = Keys.parse("i1:205;11;kt-3@ks-1;ke-2005;pt-6060;q-3")
assert lot.extra.quantity == 3
assert lot.to_variant_key() == "i1:205;11;kt-3@ks-1;ke-2005;pt-6060"

report = SKU.project(lot)
assert report.sku == "205;11;kt-3;ks-1;ke-2005"
assert report.omitted_fields == ("strange_parts", "quantity")
```

An **Item Identity Key (IIK)** records the fields a particular representation can express.
Store the original source precision alongside it. If a listing hides spells, its short key
cannot tell you whether spells are absent.

| You need | Use | Keep in mind |
| --- | --- | --- |
| All represented item properties | `item.to_full_key()` | Includes quantity and condition. Metadata stays separate |
| Stable intrinsic TF2 variant | `item.to_variant_key()` | Record profile `tf2_variant@1`. Check eligibility and condition separately |
| A trading integration that expects SKU | `SKU.project(item)` | Check `omitted_fields` before sending |
| A custom comparison | `item.to_match_key(MatchPolicy(...))` | Name and version your policy |
| A stream of repeated keys | `Keys.iter_parse(keys)` | Bounded per-iterator reuse, preserves order |
| An item by name | `parse_market_hash_name_result(name, schema)` | Inspect `unknown_traits` and `lossy` |

## Build from known attributes

```python
from steamcall_tf2_identity import Item, ItemCore, ItemExtra, Keys

item = Item(ItemCore(205, 11, killstreak_tier=3), ItemExtra(sheen_id=1))
assert item.to_full_key() == "i1:205;11;kt-3@ks-1"
assert Keys.parse(item.to_full_key()) == item
```

Malformed IIK raises `KeyParseError`. Invalid SKU raises `ParseError`. Invalid typed
model values raise `ValueError`. See the [negative test vectors](spec/vectors.json).
This library checks structure and numeric bounds. A game schema is needed to verify that a
particular combination can exist. No live offers, prices or inventory downloads are included.
