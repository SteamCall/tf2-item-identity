# IIK i1 wire reference

Use the tuple (app 440, codec i1, profile, key). The same text can occur in several profiles.
An IIK identifies TF2 properties, never a globally unique asset or an execution guarantee.

```text
key        = "i1:" uint ";" uint (";" core)* ["@" extra (";" extra)*]
uint       = 1 to 10 ASCII decimal digits, 0 to 4294967295
spell      = uint "." uint
ingredient = (uint | "x") "~" uint "~" positive "~" (tier | "x")
tier       = 0 to 3
positive   = uint greater than zero
```

The header stores defindex and quality. Unknown versions, duplicate tokens for the same
field, empty components, signs and whitespace fail. Input is bounded to 16,384 characters,
32 tokens per section including the header and 128 entries per repeated field. The reader
accepts unordered tokens and leading zeroes. The writer emits minimal decimal values and
the order below. An absent optional numeric field is null. A zero value is retained unless
a specific default is defined below.

The template's core and extra rules expand to the literal prefixes in the following tables.
Repeated-field lists contain one to 128 entries separated by ASCII commas. A core flag appears
as its literal token. Scalar payloads are unsigned integers unless a field defines a narrower
range. The length limit includes the three-character `i1:` prefix. A present token always has
a nonempty payload when its grammar calls for one.

| Core tokens, in order | Meaning |
| --- | --- |
| `uN`, `a` | Unusual effect, Australium |
| `nc`, `nt` | Uncraftable, untradable. Both flags default to positive eligibility in the model |
| `pkN`, `wN` | Paint kit, wear 1–5 |
| `kt-N`, `eq-N`, `td-N` | Killstreak tier (0 omitted), elevated quality, target definition |
| `f`, `cN` | Festivized, crate series |
| `od-N`, `oq-N` | Output definition, output quality |

| Extra tokens, in order | Meaning |
| --- | --- |
| `p-N`, `ks-N`, `ke-N` | Paint, sheen, killstreaker |
| `sp-` + comma-separated spells | Deduplicate and sort by numeric definition then value |
| `pt-` + comma-separated uints | Deduplicate and sort Strange Parts numerically |
| `cn-N`, `ur-N`, `ut-N` | Craft number, remaining and total uses. Remaining cannot exceed a known total |
| `ri-` + comma-separated ingredients | Definition, quality, count and tier. `x` represents an unspecified value |
| `q-N` | Lot quantity, minimum one, omitted when one |

Sort ingredients by quality, count, known definition before missing definition, definition
and tier (missing tier first). Preserve multiplicity. For example, `i1:205;11@ri-x~6~2~x`
has one ingredient requesting two units. Metadata including owner, asset ID, original ID,
custom text, level and provider is outside the grammar. An optional `#a-` match suffix
belongs to the exact-instance comparison helper. Do not feed that composite to `Keys.parse`.

## Profiles

| API or profile | Fields beyond definition and other retained core properties |
| --- | --- |
| `to_base_key()`, `pricing`, `listing` | All core fields, including tradability |
| `to_full_key()` | All core fields and all represented extras |
| `tf2_variant@1` | Core without tradability, plus paint, sheen, killstreaker, spells, parts and recipe requirements |
| `bot_match` | All core fields, paint, sheen, killstreaker and craft numbers at most 100 |
| `full_trade` | All core fields and extras except lot quantity |
| `exact_instance` | `full_trade` fields plus a required local `#a-` asset suffix |

`to_match_key()` defaults to legacy pricing. Store a profile name and revision explicitly.
Projection equality means equality of the represented fields under that policy. Check scope,
source coverage, eligibility, quantity and time before making a trading or aggregation decision.
See the [attribute matrix](attributes.md) for fields that require separate evidence.

The package version controls Python API compatibility. Wire changes need a new prefix.
Attribute selection changes need a new named profile. Keep older vectors and test both readers
before migrating stored keys. [Portable fixtures](../spec/vectors.json) cover valid projections
and expected errors. Each accepted input must canonicalize idempotently.
