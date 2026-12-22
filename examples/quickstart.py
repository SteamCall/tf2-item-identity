"""Run after installation. No schema download or API key is needed."""

from steamcall_tf2_identity import SKU, Keys

item = Keys.parse("i1:205;11;kt-3@ks-1;ke-2005;pt-6060;q-3")
print("Full", item.to_full_key())
print("Variant", item.to_variant_key())
report = SKU.project(item)
print("SKU", report.sku)
print("Not represented", report.omitted_fields)
assert item.to_variant_key() == "i1:205;11;kt-3@ks-1;ke-2005;pt-6060"
assert report.omitted_fields == ("strange_parts", "quantity")
