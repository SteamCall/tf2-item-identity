# Changelog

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
