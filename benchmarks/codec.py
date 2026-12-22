"""Median of repeat runs in microseconds per operation."""

import platform
from statistics import median
from timeit import repeat

from steamcall_tf2_identity import SKU, Item, ItemCore, Keys


def main() -> None:
    print(platform.python_version(), platform.system())
    rich = "i1:205;11;kt-3@ks-1;ke-2005;sp-1009.1;pt-6060,6061;q-3"
    item = Keys.parse(rich)
    for name, fn in {
        "construct": lambda: Item(ItemCore(5021, 6)),
        "parse_simple": lambda: Keys.parse("i1:5021;6"),
        "parse_rich": lambda: Keys.parse(rich),
        "format_rich": item.to_full_key,
        "sku": lambda: SKU.from_string("5021;6"),
        "project": item.to_match_key,
    }.items():
        print(f"{name:16s} {median(repeat(fn, number=10000, repeat=5)) * 100:.3f} us/op")

    batch = [rich, "i1:5021;6"] * 500
    for size in (0, 256):
        timing = (
            median(
                repeat(
                    lambda size=size: list(Keys.iter_parse(batch, cache_size=size)),
                    number=10,
                    repeat=5,
                )
            )
            * 100
        )
        print(f"batch cache={size}: {timing:.3f} us/key (two repeated keys)")


if __name__ == "__main__":
    main()
