# TF2 attributes and evidence

The app ID (440) scopes the codec. A definition identifies a schema entry. A variant
distinguishes represented intrinsic attributes of that definition. A market group is a
versioned pricing projection of a variant or a venue-defined product. A listing needs a
venue-scoped reference. A physical Steam asset needs its app, inventory context, owner scope
and asset reference. Ownership changes can change that reference. A source's original asset ID
is evidence for lineage which requires separate verification.

| Attribute | i1 representation | `tf2_variant@1` | Interpretation and caveats |
| --- | --- | --- | --- |
| Definition, quality | Header | Yes | Schema IDs, including numeric zero |
| Craftable, tradable | `nc`, `nt` | Craftable only | Keep eligibility evidence separately. Absent flags decode to positive eligibility for compatibility |
| Australium, Festivized | `a`, `f` | Yes | Absent flags decode to false. Check source coverage independently |
| Unusual effect | `u` | Yes | Observed effect ID. A venue may expose only the quality or a bucket |
| Killstreak tier, sheen, killstreaker | `kt-`, `ks-`, `ke-` | Yes | Tier zero is canonicalized away. A source may show tier and hide sheen and killstreaker |
| Cosmetic paint, paint kit, wear | `p-`, `pk`, `w` | Yes | Paint ID, kit ID and wear tier. A seed, team color or precise float needs separate evidence |
| Elevated quality | `eq-` | Yes | Distinct from base quality. SKU represents elevated Strange only |
| Strange Parts, Halloween spells | `pt-`, `sp-` | Yes | Sets of part IDs and spell pairs. Counters and unknown descriptions stay outside the key |
| Craft number | `cn-` | No | Instance detail. Optional input to a pricing policy for numbered premiums |
| Crate series | `c` | Yes | Series evidence can come from an attribute, known schema semantics or a label |
| Tool target, output definition and quality | `td-`, `od-`, `oq-` | Yes | One represented output. Multiple outputs require another representation |
| Recipe inputs and quantities | `ri-` | Yes | Total requirements preserve duplicates. A named ingredient needs a schema mapping. GC fulfilled counts stay in source evidence |
| Remaining and total uses | `ur-`, `ut-` | No | Mutable condition. Zero remaining differs from unknown remaining |
| Lot quantity | `q-` | No | Positive quantity, default one. Lot amount differs from number of uses |
| Custom name, custom description, item level | `ItemMeta` | No | Instance metadata, excluded from full keys and SKUs |
| Asset ID, original asset ID, source | `ItemMeta` | No | Caller retains full context and controls access. The legacy instance suffix has caller-defined scope |
| Exact paint pattern or seed, rare texture placement, trade lock expiration, gifted provenance | Outside i1 | No | Retain as source evidence where available. Treat economically material unknowns as insufficient for exact comparisons |

Every parser returns a model of represented properties. A missing optional field or default
in that model can mean absent, unreported, unsupported, or unknown. Persist those states in
the application when they affect a decision. A supplied trait that fails a required lookup
raises `SchemaLookupError` on strict paths. Other unrecognized provider data can fall outside
the adapter's vocabulary. Preserve allowed raw identifiers and quarantine evidence that is too
coarse or ambiguous for the requested projection.

Store wire scheme and version separately from the projection and mapping revision.
See the [i1 reference](iik-v1.md) and [integration guide](integration.md).
