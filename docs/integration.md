# Integration guide

## Admit an observation

1. Verify app 440 and the provider's declared field coverage before constructing an item.
2. Keep the provider reference, time, quantity, condition, evidence and unknown fields beside it.
3. Derive a variant only at supported precision. A SKU estimate stays a SKU estimate.
4. Check whether two prices share units, terms, eligibility and condition before comparing them.

```python
from steamcall_tf2_identity import Keys, KeyParseError, SKU

try:
    Keys.parse("i1:205;11;kt-2;kt-3")
except KeyParseError:
    pass  # Reject the record or quarantine the source reference.

item = SKU.from_string("5021;6")
assert item.to_base_key() == "i1:5021;6"
```

`SKU.from_string` rejects unknown tokens by default. `strict=False` skips unknown tokens
only for explicitly lossy imports. Duplicate fields remain invalid. Supported SKU tokens in
canonical order are `uN australium uncraftable untradable pN wN pkN strange kt-N ks-N ke-N
td-N festive cN od-N oq-N` separated by semicolons after defindex and quality.
`strange` encodes elevated quality 11. Optional `nN` requires `include_nonstandard=True`
on output. A round trip cannot restore omitted data. `SKU.project` lists omitted non-metadata
fields by comparing the result with a decoded SKU.

```python
from steamcall_tf2_identity import SKU

decoded = SKU.parse_result("205;11;kt-3")
assert "spells" in decoded.unknown_traits
assert decoded.ignored_token_count == 0
```

`unknown_traits` describes fields outside the decoded SKU representation. Track the producer's
actual field coverage separately, including optional SKU fields a producer may leave out.

## Public interfaces

| Interface | Use |
| --- | --- |
| `ItemCore`, `ItemExtra`, `ItemMeta`, `Item` | Immutable values, construction and projection |
| `RecipeInput`, `SpellRef` | Typed components with deterministic ordering |
| `ItemDraft` | Mutable assembly of source adapters |
| `Keys`, `SKU` | Wire encoding, decoding and loss reports |
| `MatchPolicy`, `normalize_item` | Explicit field selection. See [profiles](iik-v1.md#profiles) |
| `NameFormatter` | Human-readable names using schema labels. Use keys for round trips |
| `MarketHashNameParser`, `DisplayNameParser` | Best-effort recognition. Read `parse_result` for unknown traits |
| `MemorySchemaProvider`, `CompositeSchemaProvider`, `NullSchemaProvider` | Offline lookups, ordered fallback and an empty provider |

## Reuse a schema

Use `MemorySchemaProvider` for an application-supplied catalog or
`load_memory_provider_snapshot_file(path)` for a trusted local snapshot. Construct a parser
once per schema revision. Retain the schema revision alongside observations. The package does
not fetch a schema. Keep legacy source-specific clients and credentials in your application.

### Resolve aliases with catalog evidence

Give the provider the Valve definition's effective prefab names in
`ItemsGameItem.prefabs` and its string-valued static attributes in `static_attrs`.
A fixed decorated definition supplies `paintkit_proto_def_index`. A `paintkit_tool`
definition identifies a War Paint kit, and a distinct `paintkit_base` definition identifies
the target weapon by name. Populate `paintkits_by_id` so two kits with the same label can
be distinguished by the item definition. Conflicting candidates raise `SchemaLookupError`.
Keep explicit Australium mappings in `australium_defindexes_by_name`. They apply to names
with the Australium qualifier and leave ordinary unqualified name lookups unchanged.

A reviewed `market_defindexes_by_name` entry applies only to the whole market hash name.
An exact definition takes precedence. A coarse result sets `item.meta.market_definition_alias`
and can produce a base, pricing or listing key. SKU, full, variant and trade key generation reject it.
Store the market scope beside the coarse key. Display names alone cannot authorize this lookup.
Steam class and instance IDs join assets to descriptions. A Wiki action on a shared market
description identifies the Wiki destination. Supply a verified `defindex` to resolve the asset.

```python
from steamcall_tf2_identity import MemorySchemaProvider, SchemaItem, parse_market_hash_name_result

catalog = MemorySchemaProvider(
    schema_items={300: SchemaItem(300, "Sample Key"), 301: SchemaItem(301, "Sample Key")},
    market_defindexes_by_name={"Sample Key": 300},
)
result = parse_market_hash_name_result("Sample Key", catalog)
assert result.item.meta.market_definition_alias
assert result.item.to_match_key("pricing") == "i1:300;6"
assert "defindex" in result.unknown_traits
```

```python
from steamcall_tf2_identity import MemorySchemaProvider, SchemaItem, SteamInventoryParser

schema = MemorySchemaProvider(
    schema_items={18: SchemaItem(defindex=18, item_name="Rocket Launcher")}
)
parser = SteamInventoryParser(schema)
page = {
    "success": 1,
    "assets": [{"appid": 440, "contextid": "2", "assetid": "1", "classid": "9", "instanceid": "0"}],
    "descriptions": [{"appid": 440, "classid": "9", "instanceid": "0", "name": "Rocket Launcher"}],
}
assert [item.to_full_key() for item in parser.iter_items(page)] == ["i1:18;6"]
```

`SteamInventoryParser.iter_items` joins one supplied page by class and instance. It raises
`KeyError` on a missing description in the low-level iterator and `ParseError` for conflicting
descriptions, duplicate assets in a context, an unsuccessful response or another game.
The `parse_item` entry point reports malformed inputs via `ParseError`.
Validate the complete page before committing any yielded result.
Pagination, transport retries, timestamps and owner scopes belong to the caller.
The Econ adapter recognizes the whole Steam description line `( Not Usable in Crafting )`.
The combined line `( Not Tradable, Marketable, or Usable in Crafting )` also sets tradability
to false. A contradictory explicit tradability flag raises `ParseError`.

Both Steam adapters skip case-wide loot effect lists headed `Case Global Unusual Effect(s)`
when determining an item's effect. Entries marked `usertext` never supply identity fields.
If the market hash name and description supply no series number, provide the Valve definition's
`set supply crate series` in `ItemsGameItem.static_attrs`. The adapters use it only for a
resolved definition. A catalog without that attribute leaves an unreported series unknown.

### Strange Parts in Steam descriptions

Populate `SchemaItem.builtin_strange_scores` with the complete reviewed list of possible
built-in score labels for that definition and source language. Include inherited and implicit
counters where applicable. Use `None` if that coverage is unknown. An empty tuple represents
a known empty list. Schema snapshots preserve this distinction.

Econ can use the English `(Score: count)` line and the unparenthesized painted-item form when
Steam marks the description as a stat attribute, the definition is resolved, and the schema
provides a part mapping for the score. Built-in labels and their mapped aliases are excluded.
Restricted scores, such as a score filtered to a map, and ordinary text are left as source
evidence. The explicit `Strange Part: Name` form remains available for adapters that report
the part directly. Encoded part IDs identify attachments independently of their counter totals.

Valve's item description generator shares the score rendering across built-in and applied stats.
The game's item definition and inherited prefabs supply the built-in context.
[Valve Source SDK 2013](https://github.com/ValveSoftware/source-sdk-2013/blob/20709ee115380dea9bdab5da70243262d25ae1dd/src/game/shared/econ/econ_item_description.cpp#L1137-L1233)
`BptfParser`, `EconParser`, `TF2GCParser` and `TF2APIParser` accept their own source-specific
records through `parse_item`. Validate source shape before use. `SchemaLookupError` is a
specialized `ParseError` for recognized traits or names that require an unambiguous schema
mapping. Retry those records after reviewing the schema revision. Quarantine malformed or
unsupported records and track unresolved trait counts. Handle errors by class and avoid logging
supplier payloads. Treat parser output as partial until the source contract proves completeness.

Validate a schema snapshot before sharing a provider across threads. Treat provider dictionaries
as read-only after construction. A changed schema should produce a fresh provider and parser.
The versioned snapshot format has a 64 MiB file limit, rejects malformed or duplicated JSON
members and retains a caller-supplied schema timestamp.

### GC eligibility evidence

Supply the original GC origin and flags. To qualify a store purchase for crafting, supply the
purchase-time flag and the effective `can_craft_if_purchased` capability from the Valve schema.
The GC adapter evaluates permanent trade restrictions and item expiry or loaner evidence.
Use the source's trade-lock timestamp and observation time to evaluate a temporary trade hold.

## Repeated reads and upgrades

`Keys.iter_parse` caches up to 256 short keys per iterator. Set `cache_size=0` for unique inputs,
maximum 4096. Keys longer than 512 characters bypass caching. The first invalid key stops the
iterator. Call `Keys.parse` per row if you need individual error handling.

Run `python benchmarks/codec.py` against an installed candidate to measure the cost of
validation and cache reuse. It compares unique, repeated, eviction and mixed streams, and
measures decorated name lookup and inventory joins against a synthetic schema.
Reported p95 values are across batch means. Benchmark your own admissible key and source mix.

When upgrading from a permissive integration, count rejected rows by reason before switching.
Explicitly handle signed placeholders, zero quantities, duplicate tokens and string booleans.
New code should import from `steamcall_tf2_identity`. Keep original input outside the library
where permitted. Run [the example](../examples/quickstart.py) and the portable vectors first.
