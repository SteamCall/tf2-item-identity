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

## Reuse a schema

Use `MemorySchemaProvider` for an application-supplied catalog or
`load_memory_provider_snapshot_file(path)` for a trusted local snapshot. Construct a parser
once per schema revision. Retain the schema revision alongside observations. The package does
not fetch a schema. Keep legacy source-specific clients and credentials in your application.

```python
from steamcall_tf2_identity import MemorySchemaProvider, SchemaItem, SteamInventoryParser

schema = MemorySchemaProvider(schema_items={18: SchemaItem(defindex=18, item_name="Rocket Launcher")})
parser = SteamInventoryParser(schema)
assert list(parser.iter_items({"success": 1, "assets": [], "descriptions": []})) == []
```

`SteamInventoryParser.iter_items` joins one supplied page by class and instance. It raises
`KeyError` on a missing description and `ValueError` on conflicting descriptions, an unsuccessful
response or another game. Validate the complete page before committing any yielded result.
Pagination, transport retries, timestamps and owner scopes belong to the caller.
`BptfParser`, `EconParser`, `TF2GCParser` and `TF2APIParser` accept their own source-specific
records through `parse_item`. Validate source shape before use. Missing schema lookups or
unrecognized text may leave traits unobserved. These compatibility adapters cannot establish
field completeness.

## Repeated reads and upgrades

`Keys.iter_parse` caches up to 256 short keys per iterator. Set `cache_size=0` for unique inputs,
maximum 4096. Keys longer than 512 characters bypass caching. The first invalid key stops the
iterator. Call `Keys.parse` per row if you need individual error handling.

When upgrading from a permissive integration, count rejected rows by reason before switching.
Explicitly handle signed placeholders, zero quantities, duplicate tokens and string booleans.
New code should import from `steamcall_tf2_identity`. Keep original input outside the library
where permitted. Run [the example](../examples/quickstart.py) and the portable vectors first.
