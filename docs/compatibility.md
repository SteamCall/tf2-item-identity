# 1.x compatibility

Pin the exact library version and wheel digest in a test environment before upgrading.
Keep the prior wheel and original records for rollback.
The package does not need network access at runtime.

## Compatibility contract

| Surface | Guarantee for 1.x |
| --- | --- |
| Python | Import from `steamcall_tf2_identity`. Public names in `__all__` and documented calls support compatible additions across 1.x. Internal modules are implementation details. |
| Identity | The [i1 grammar](iik-v1.md) and canonical output for valid keys are fixed. A wire change needs a separate prefix. |
| Projection | Use `tf2_variant@1` explicitly. A change to the set of fields retained will use another profile. |
| Source adapters | Typed inputs and result shapes are public. Schema mappings and recognition can improve. Record schema and package versions and replay a sample per source before upgrading. |
| Errors | Handle exception types. Messages can change. Validation fixes may reject previously accepted malformed records. |

An exact-instance match requires a nonempty ASCII asset reference up to 128 characters
(letters, digits, underscore or hyphen). Compare only within the same game, owner scope
and inventory context. The suffix is a local comparison aid. It is unsuitable for public
price series. `include_custom_text` only preserves text in `normalize_item` results.
No key contains custom text. Treat metadata, including original IDs, as private.

```python
from steamcall_tf2_identity import Item, ItemCore, ItemMeta, KeyParseError, Keys

item = Item(ItemCore(18, 6), meta=ItemMeta(asset_id="sample-42"))
assert item.to_match_key("exact_instance") == "i1:18;6#a-sample-42"
assert item.to_full_key() == "i1:18;6"
try:
    Keys.parse(item.to_full_key()).to_match_key("exact_instance")
except KeyParseError:
    pass
else:
    raise AssertionError("an IIK alone does not identify an asset")
```

## Upgrade from 1.0.0

Replay Steam Inventory and Econ records with the same schema to compare Wiki definitions,
crate series, recipe outputs and eligibility. Review any conflicts between official Loaner
restrictions and trade flags before using those records for trades.

The optional [market SKU projections](integration.md#project-a-killstreak-kit-fabricator-to-a-market-sku)
can provide a price lookup when the exact parser rejects an ambiguous target. For example,
the name Bat can refer to definitions 0 and 190. The market convention for a Killstreak
Bat Kit selects 190. Keep the SKU and its `inferred_fields` and `omitted_fields` together.
Decoding that SKU preserves the inferred target and cannot recover omitted recipe inputs.

## Upgrade from 0.2.0rc1

1. Replay [portable vectors](../spec/vectors.json) and a permitted sample of source records.
   Compare canonical keys, variant groups, SKU omissions and rejects by source.
2. Reject invalid policy flags. Send a boolean or integer 0/1 for API permission flags.
   Supply positive recipe counts. GC schema
   unlimited-use flags no longer overwrite the supplied lot quantity. Keep such flags
   separately if your application needs them.
3. For an exact match, pass the asset ID separately. On missing IDs, quarantine or explicitly
   choose a less precise profile. Never silently substitute a variant for an instance.
4. Switch readers before writers. Stop on unexplained merges or splits. To roll back, restore
   the prior dependency pin and regenerate derived keys from stored, permitted inputs.
   A lossy SKU cannot restore the original record.

## Revalidate rc1 parser output

For `1.0.0rc2`, keep the stored i1 wire text and its original profile version. Replay
affected source records with the same schema where possible and compare old and new results:

- Fractional identifiers, malformed binary values and conflicting duplicate source evidence
  now raise `ParseError`. Input type checks include source integers, flags and snapshots.
- Ambiguous names, unmapped named ingredients and recognized but unmapped effects, paint, parts
  and spells raise `SchemaLookupError` in the relevant adapter. Populate explicit aliases and
  item mappings from reviewed schema evidence. Preserve actual wildcard inputs.
- GC counts store total required amounts. A partially or fully fulfilled recipe previously
  emitted remaining counts or omitted the fulfilled ingredient. Replay GC records from raw
  evidence for affected items. Never infer the original requirement from an old key alone.
- The parser can now recover a craft number from the corresponding TF2 attribute.
  Recipe tier zero remains distinct from an unspecified tier when supplied explicitly.

For affected records, compare both new and old keys per source and schema revision.
Quarantine unresolved one-to-many mappings and rebuild derived indexes after reviewing the
split or merge. Preserve old observations and their original semantics during rollout.

## Revalidate rc2 parser output

For `1.0.0rc3`, supply pinned Valve static attributes and prefab names to qualify contextual
paint kit lookups. A fixed decorated item now resolves to its catalog definition when sufficient
evidence exists. A War Paint title resolves to its applicable base definition or its tool
definition, according to the named item. Older name-only snapshots retain their ambiguity.

Explicit market aliases produce items with `ItemMeta.market_definition_alias=True`. Route them
through a scoped pricing or listing projection and retain that evidence outside i1. The i1 reader
does not reconstruct the projection scope. Item definitions explicitly supplied by Econ or Steam
Inventory retain precedence over inferred market definitions.

Replay Steam descriptions with explicit crafting restrictions. They now produce `nc` in
applicable keys. Check rekeys against the source evidence before replacing stored projections.
The i1 grammar and registered profile field selection stay the same.

## Revalidate rc3 parser output

With reviewed built-in score labels in the schema, `1.0.0rc4` can recover applied Strange
Parts from Steam counter lines. Reprocess the source descriptions to add `pt-` to affected
keys and update derived variant mappings. Snapshots that omit built-in score coverage retain
the previous inference behavior. Counter totals and catalog metadata stay outside i1.

## Revalidate rc5 parser output

In `1.0.0rc6`, route market aliases through scoped pricing or listing keys. SKU output now
requires a resolved item definition. Treat a SKU previously generated from a market alias as
a market observation and replay its source before using it as a definition reference.

Replay TF2 API and GC records with stored craft numbers or Australium flags. TF2 API now
uses the resolved definition's static crate series when the record omits the series attribute.
Replay GC records that derive trade or craft eligibility from origin, flags, quality, expiry
or loan status. Pass effective Valve schema capabilities for store purchases.
Quarantine repeated recipe slots and nested recipe components. A repeated ingredient can
still appear in distinct slots. Steam descriptions containing a combined crafting and trade
restriction can add `nc` and `nt` to a full key. Review those records before replacing keys.

Before stable release, require green supported-Python CI, verified distribution contents,
no unexplained differences in consumer replay, and a maintainer review of the public surface.
