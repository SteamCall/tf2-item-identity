# Changelog

## 1.0.1

- Add `EconParser.project_market_sku` for reviewed Killstreak Kits, Fabricators and Chemistry
  Sets. The market SKU records inferred fields and reports omitted recipe inputs and effects.
- Add `EconParser.project_fabricator_sku` for 27 reviewed weapon names at each of the
  Specialized and Professional Killstreak tiers. The market SKU reports its inferred target
  and fields omitted from the source record.
- Use verified target-specific chemistry set outputs when the Steam recipe output agrees.
- Use definitions reported by Steam's Item Wiki Page action in Econ and Inventory descriptions.
  Preserve supported name traits using the reported definition when the catalog agrees.
- Recognize the source's Festivized, loaner and non-economy markers. Read crate series only from
  dedicated series lines or catalog evidence.
- Document how integrations handle conflicting Loaner observations and per-asset trade checks.
- Resolve ambiguous Steam crate names when exactly one catalog definition has the reported series.
  Missing and competing series mappings stay unresolved.

## 1.0.0

- Stabilize the typed Python API, the i1 wire format and the `tf2_variant@1` projection.
- Preserve source precision when normalizing Steam Inventory, Econ, TF2 API and GC records.
  Market aliases support pricing and listing keys. SKU export requires a resolved definition.
- Support offline wheel installation on Python 3.12, 3.13 and 3.14 with zero runtime dependencies.

## 1.0.0rc6

- Require a resolved definition for SKU output. A market alias remains available for pricing
  and listing projections.
- Read combined Steam trade and crafting restrictions and reject contradictory tradability.
- Use exact integer evidence for TF2 craft numbers and Australium flags, including GC binary
  values. Recover static crate series from the same catalog in TF2 API and GC parsing.
- Reject fractional decimal strings for integral TF2 attributes before float conversion.
- Apply Valve GC origin values and permanent eligibility rules for explicit restriction flags,
  non-economy items, store purchases, temporary items and special qualities.
- Reject repeated TF2 API recipe slots and nested recipes whose requirements cannot fit i1.

## 1.0.0rc5

- Recover hidden crate series from the resolved definition's static `set supply crate series`
  attribute in Steam Inventory and Econ. Explicit series evidence keeps precedence.
- Ignore case loot effect lists in direct Econ input and exclude Steam `usertext` entries from
  identity parsing.

## 1.0.0rc4

- Recover Strange Parts from canonical Steam stat lines when a resolved item definition has
  reviewed built-in counter labels and the catalog maps the displayed stat to a part.
- Preserve the Steam attribute marker across inventory joins. Keep native counters, counter
  totals, restricted lines and unresolved evidence out of i1.
- Keep compatibility with name-only schema snapshots and explicitly named Strange Parts.

## 1.0.0rc3

- Resolve decorated names using fixed paint kit definitions and applicable War Paint bases
  from the offline catalog. Preserve distinct candidates when an exact mapping remains ambiguous.
- Support explicit, qualifier-scoped Australium aliases and separately scoped market aliases.
  Preserve market alias provenance and restrict those items to coarse identity projections.
- Read Steam's explicit crafting prohibition and preserve uncraftable name qualifiers in Econ.
- Keep the i1 wire grammar and existing projection profiles.

## 1.0.0rc2

- Reject rounded identifiers, malformed scalar GC attributes, duplicate modeled fields and
  conflicting unusual effects. Keep explicit zero values and prefer integer API evidence.
- Preserve the GC recipe requirement independently of fulfillment. Reject multiple recipe outputs.
- Require schema mappings for recognized effects, paint, parts, spells and named ingredients.
  Require an explicit alias for ambiguous item names. Resolve decorated names through the schema
  lookup protocol.
- Validate snapshot shapes, aliases, numbers and duplicate JSON members. Add SKU parse diagnostics
  and document the evidence boundary of each profile.
- Add property tests, portable vectors, synthetic benchmarks and Node 24 CI pins.
- Preserve canonical encodings of supported i1 wire inputs. Re-evaluate derived source records
  affected by the stricter parsers before using them for aggregation.

## 1.0.0rc1

- Define the 1.x API, i1 and tf2_variant@1 compatibility boundaries.
- Require an asset reference for exact-instance keys and validate comparison options.
- Validate API flags and component counts, bound nested attributes and preserve GC lot size.
- Provide typed parser results, a total recipe order and stricter archive verification.
- Keep canonical encodings of supported i1 keys unchanged.

## 0.2.0rc1 | local candidate

- Standalone Python namespace and typed offline schema and parser support.
- Added strict IIK and SKU admission, bounds, duplicate detection and loss reports.
- Added the versioned TF2 variant projection, streaming key reuse and portable vectors.
- Fixed GC Buffer decoding and truncated payload handling. Reject incompatible inventory pages.
- Preserved i1 canonical encoding for supported valid inputs. Negative placeholders, zero lots
  and ambiguous scalar tokens require explicit migration. See [integration notes](docs/integration.md).
