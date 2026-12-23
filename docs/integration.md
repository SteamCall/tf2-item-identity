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

### Project a Killstreak Kit Fabricator to a market SKU

Call `EconParser.project_fabricator_sku(econ_item)` for the 27 reviewed weapon names at each
of the Specialized and Professional Killstreak tiers. For a Steam Inventory page, use
`SteamInventoryParser.iter_econ_items` to join the assets and descriptions, then project
the eligible records with its `econ_parser`. The projection requires the corresponding
Fabricator definition from the Steam Wiki action or an explicit source definition, plus an
official recipe output line matching the exact market hash name.

| Fabricator tier | Source definition | Output kit | Example SKU for Bat |
| --- | ---: | ---: | --- |
| Specialized | 20002 | 6523 | `20002;6;kt-2;td-190;od-6523;oq-6` |
| Professional | 20003 | 6526 | `20003;6;kt-3;td-190;od-6526;oq-6` |

The result reports `target_defindex` in `inferred_fields`. The target follows the reviewed
market convention. `omitted_fields` reports observed fields missing from the result, including
recipe quantities, killstreaker, sheen, remaining uses and lot quantity when present. Craft and
trade flags are preserved. Use the standard Econ parser for exact IIKs and keep projected SKUs
under a separate market profile with their inference metadata.

The target mappings for each tier were checked against the public Valve output pool and
against archived Econ descriptions in three SKU implementations. [Valve item dictionary](https://github.com/SteamTracking/GameTracking-TF2/blob/1d60ce22623fffbb831bfa9a47a04d8d6273ca42/tf/scripts/items/items_game.txt) · [TF2Autobot Fabricator lookup](https://github.com/TF2Autobot/tf2autobot/blob/1cd6ca2deb80c2f10ab0d62bd3b8e3c606c2be3d/src/lib/extend/item/getSKU.ts#L290-L303) · [tf2-item-format](https://github.com/glencoco1337/node-tf2-item-format/blob/9e4ed8744c095e87718958b74475fbe4d78b8e85/src/static/schema.ts#L175-L194) · [tf2items](https://github.com/juice789/tf2items/blob/110b1af6fa182aed20ba062f7880cbf541cd511e/fromEconItem.js#L180-L213)

### Project a Kit or Chemistry Set to a market SKU

`EconParser.project_market_sku(econ_item)` also accepts the reviewed Fabricators, 27 reviewed
Kit targets per tier and five reviewed Collector's Chemistry Set outputs. Kit projections
require the generic shell from Steam and a matching official `This Killstreak Kit can be
applied to …` line. The SKU retains the source shell and eligibility flags. For example,
Steam lists `Killstreak Rocket Launcher Kit` by its market hash name. Backpack.tf uses
price index `1-205`, and PriceDB uses `6527;6;uncraftable;kt-1;td-205`. [Steam listing](https://steamcommunity.com/market/listings/440/Killstreak%20Rocket%20Launcher%20Kit) · [Backpack.tf price index](https://backpack.tf/stats/Unique/Killstreak%20Kit/Tradable/Non-Craftable/1-205) · [PriceDB SKU](https://pricedb.io/item/6527%3B6%3Buncraftable%3Bkt-1%3Btd-205)

The common market SKU groups by the confirmed target convention and reports observed Sheen
and Killstreaker in `omitted_fields`. Some venues use SKUs that include those traits for
effect-specific offers. Preserve the observed traits when comparing those offers. [Marketplace.tf Professional Pistol Kit](https://marketplace.tf/items/tf2/6526%3B6%3Buncraftable%3Bkt-3%3Bks-1%3Bke-2002%3Btd-209)

Chemistry Sets require a matching official recipe output line. Collector's sets use a reviewed
output with quality `14`. Strangifier sets require an existing `recipe_outputs_by_target`
entry for the source definition and target, with generic output `6522`. The projection omits
ingredient requirements and reports their presence in `omitted_fields`, so it works when
the ingredient names are ambiguous. It retains the Steam definition for the corresponding
series. For example, the Professor Speks series #2 set uses `20005;6;td-343;od-6522;oq-6`
in this projection, as on Marketplace.tf. Backpack.tf groups its recipe output with
price index `6522-6-343`. [Marketplace.tf Strangifier set](https://marketplace.tf/items/tf2/20005%3B6%3Btd-343%3Bod-6522%3Boq-6) · [Backpack.tf recipe price index](https://backpack.tf/stats/Unique/Chemistry%20Set/Tradable/Craftable/6522-6-343)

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
When Steam supplies an `Item Wiki Page...` action pointing to its canonical TF2 Wiki redirect,
both Steam adapters use the numeric definition in the link. The lookup is local. Conflicting
Wiki actions or conflicts with an explicit `defindex` raise `ParseError`. The schema and the
other observed fields still determine the supported traits and recipe targets.
For a verified Strangifier chemistry set, a snapshot may supply a
`recipe_outputs_by_target` entry keyed by recipe definition and then target definition.
Econ requires the output line to agree with the confirmed target and result before using
that entry. Ingredient names still require independent unambiguous resolution.
Steam renders the remaining ingredient quantities. GC and TF2 API can supply original
requirements, so compare those fields only with matching recipe-progress evidence.
Validate the complete page before committing any yielded result.
Pagination, transport retries, timestamps and owner scopes belong to the caller.
The Econ adapter recognizes the whole Steam description line `( Not Usable in Crafting )`.
The combined line `( Not Tradable, Marketable, or Usable in Crafting )` also sets tradability
to false. A contradictory explicit tradability flag raises `ParseError`.
Official loaner and non-economy restriction lines also prohibit trading and crafting. The
official `Festivized` attribute sets the corresponding flag. Loot descriptions mentioning a
series of possible drops do not supply a crate series.

Both Steam adapters skip case-wide loot effect lists headed `Case Global Unusual Effect(s)`
when determining an item's effect. Entries marked `usertext` never supply identity fields.
If the market hash name and description supply no series number, provide the Valve definition's
`set supply crate series` in `ItemsGameItem.static_attrs`. The adapters use it only for a
resolved definition. A catalog without that attribute leaves an unreported series unknown.
When a Steam market name includes the series and several catalog definitions share the item
name, the memory provider can resolve a unique definition with that static series. Supply
the definition's verified series through the same snapshot attribute. Missing or competing
matches retain the unresolved outcome.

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

### Handle conflicting Econ eligibility

The official `Loaner` restriction can conflict with positive Steam Inventory trade and market
flags. The exact Econ parser rejects this conflict. Keep the affected asset reference and
the reason for review. A shared item name, class or numeric origin gives no independent
evidence about an individual asset. GC uses the quest loaner attributes and expiry to detect
temporary items. A confirmed Steam Market listing shows market eligibility at the time of the
listing. Trading bots need current trade eligibility for the specific asset and must check
for a trade hold before acting. [Valve GC eligibility rules](https://github.com/ValveSoftware/source-sdk-2013/blob/20709ee115380dea9bdab5da70243262d25ae1dd/src/game/shared/econ/econ_item_interface.cpp#L1312-L1345)

For per-asset error handling, iterate over `SteamInventoryParser.iter_econ_items(page)` and
catch `ParseError` around each `econ_parser.parse_item(record)` call. Keep schema or page
failures separate from item failures. For market coverage, try `project_market_sku(record)`
on the reviewed tool families and record `inferred_fields` and `omitted_fields` with the
projected SKU. Treat that SKU as a price lookup and require separately verified item properties
and eligibility before sending a trade. For an inventory page join failure, retry or quarantine
the page with its source reference, even if an iterator yielded earlier records.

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
