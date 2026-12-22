"""Measure synthetic codec, lookup and parsing costs on an installed package."""

import argparse
import json
import platform
import tracemalloc
from collections import deque
from collections.abc import Callable
from functools import partial
from importlib.metadata import version
from itertools import repeat
from statistics import median, quantiles
from time import perf_counter_ns

from steamcall_tf2_identity import (
    SKU,
    EconParser,
    Item,
    ItemCore,
    KeyParseError,
    Keys,
    MemorySchemaProvider,
    SchemaItem,
    SteamInventoryParser,
    normalize_item,
)

SIMPLE = "i1:5021;6"
RICH = "i1:205;11;kt-3@ks-1;ke-2005;sp-1009.1;pt-6060,6061;q-3"
INVALID = "i1:205;6@q-0"


def measure(operation: Callable[[], object], count: int, samples: int) -> dict[str, float]:
    start = perf_counter_ns()
    operation()
    first = (perf_counter_ns() - start) / count / 1000
    times = []
    for _ in range(samples):
        start = perf_counter_ns()
        operation()
        times.append((perf_counter_ns() - start) / count / 1000)
    middle = median(times)
    return {
        "first_us_per_record": first,
        "median_us_per_record": middle,
        "p95_sample_mean_us_per_record": quantiles(times, n=20, method="inclusive")[-1],
        "records_per_second_at_median": 1000000 / middle,
    }


def allocation_peak(run: Callable[[], object]) -> tuple[int, int]:
    tracemalloc.start()
    try:
        run()
        return tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()


def invalid_key() -> None:
    try:
        Keys.parse(INVALID)
    except KeyParseError:
        pass
    else:
        raise AssertionError("Invalid benchmark key was accepted")


def batch_keys(size: int, mix: str) -> list[str]:
    if mix == "repeated":
        return [SIMPLE if i % 2 else RICH for i in range(size)]
    if mix == "eviction":
        return [f"i1:{10000 + i % 257};6" for i in range(size)]
    return [
        (SIMPLE if i % 2 else RICH) if mix == "mixed" and i % 5 else f"i1:{10000 + i};6"
        for i in range(size)
    ]


def consume(keys: list[str], slots: int) -> None:
    deque(Keys.iter_parse(keys, cache_size=slots), maxlen=0)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--sizes", nargs="+", type=int, default=[1000, 10000, 100000])
    cli.add_argument("--samples", type=int, default=7)
    args = cli.parse_args()
    if args.samples < 2 or not args.sizes or min(args.sizes) < 1:
        cli.error("Use positive sizes and at least two samples")

    schema = MemorySchemaProvider(
        schema_items={
            **{i: SchemaItem(i, f"Sample weapon {i}") for i in range(1000, 6000)},
            205: SchemaItem(205, "Example Launcher", item_quality=11),
        },
        paintkits_by_name={"example finish": 23},
    )
    econ = EconParser(schema)
    inventory = SteamInventoryParser(schema)
    item = Keys.parse(RICH)
    raw = {"market_hash_name": "Example Finish Example Launcher (Factory New)", "amount": "1"}
    operations = {
        "construct": lambda: Item(ItemCore(5021, 6)),
        "parse_simple": lambda: Keys.parse(SIMPLE),
        "parse_complex": lambda: Keys.parse(RICH),
        "format_complex": item.to_full_key,
        "sku_parse": lambda: SKU.from_string("205;11;kt-3;ke-2005"),
        "sku_project": lambda: SKU.project(item),
        "variant_project": item.to_variant_key,
        "normalize_bot_match": lambda: normalize_item(item, "bot_match"),
        "schema_lookup": lambda: schema.get_defindex_by_name("Sample weapon 5199"),
        "econ_decorated": lambda: econ.parse_item(raw),
        "invalid_key": invalid_key,
    }

    def run_operations(op: Callable[[], object]) -> None:
        for _ in repeat(None, 1000):
            op()

    def consume_inventory(page: dict) -> None:
        deque(inventory.iter_items(page), maxlen=0)

    report = {
        "interpreter": platform.python_implementation() + " " + platform.python_version(),
        "platform": platform.system() + " " + platform.machine(),
        "distribution": version("steamcall-tf2-identity"),
        "samples": args.samples,
        "micro": {},
        "batches": [],
        "inventory_pages": [],
    }
    for name, operation in operations.items():
        timing = measure(partial(run_operations, operation), 1000, args.samples)
        started = perf_counter_ns()
        operation()
        timing["single_sample_us"] = (perf_counter_ns() - started) / 1000
        report["micro"][name] = timing

    for size in args.sizes:
        for mix in ("repeated", "unique", "mixed", "eviction"):
            keys = batch_keys(size, mix)
            allocation_keys = keys[:10000]
            for slots in (0, 256):
                timing = measure(partial(consume, keys, slots), size, args.samples)
                retained, peak = allocation_peak(partial(consume, allocation_keys, slots))
                report["batches"].append(
                    dict(
                        size=size,
                        mix=mix,
                        cache_slots=slots,
                        allocation_sample=len(allocation_keys),
                        allocation_retained_bytes=retained,
                        allocation_peak_bytes=peak,
                        **timing,
                    )
                )
        page = {
            "assets": [
                {"assetid": str(i), "contextid": "2", "classid": str(i % 100), "instanceid": "0"}
                for i in range(size)
            ],
            "descriptions": [
                {
                    "classid": str(i),
                    "instanceid": "0",
                    "market_hash_name": f"Sample weapon {i + 1000}",
                }
                for i in range(100)
            ],
        }
        timing = measure(partial(consume_inventory, page), size, args.samples)
        report["inventory_pages"].append(dict(size=size, descriptions=100, **timing))
    try:
        import resource
    except ImportError:
        pass
    else:
        report["process_max_rss_native"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
