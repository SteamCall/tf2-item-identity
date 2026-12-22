from collections import defaultdict
from itertools import product

from steamcall_tf2_identity.codecs.keys import Keys
from steamcall_tf2_identity.model.item import Item, ItemCore, ItemExtra, SpellRef
from steamcall_tf2_identity.policies import MatchPolicy


def test_grid() -> None:
    policy = MatchPolicy(
        include_paint=True,
        include_spells=True,
        include_strange_parts=True,
        include_sheen=True,
        include_killstreaker=True,
        include_recipe_inputs=True,
        include_craftable=True,
        include_tradable=False,
        include_craft_number=False,
        include_uses=False,
        include_quantity=False,
        include_custom_text=False,
        include_asset_id=False,
    )
    variants = product(
        (1, 2),
        (2005, 2006),
        ((), (2, 3)),
        ((), (SpellRef(1, 1),)),
        (False, True),
        (False, True),
    )
    states = list(product((False, True), (1, 3), (None, 2), (None, 42)))
    counts, forward, reverse = defaultdict(set), defaultdict(set), defaultdict(set)
    n = 0
    for signature in variants:
        sheen, effect, parts, spells, fest, craft = signature
        for tradable, qty, uses, number in states:
            item = Item(
                ItemCore(
                    205, 11, killstreak_tier=3, festivized=fest, craftable=craft, tradable=tradable
                ),
                ItemExtra(
                    sheen_id=sheen,
                    killstreaker_id=effect,
                    strange_parts=parts,
                    spells=spells,
                    quantity=qty,
                    uses_remaining=uses,
                    craft_number=number,
                ),
            )
            key = item.to_match_key(policy)
            assert key == item.to_variant_key()
            assert Keys.parse(key).to_full_key() == key
            assert Keys.parse(item.to_full_key()) == item
            forward[signature].add(key)
            reverse[key].add(signature)
            for label, value in (
                ("sku", item.to_sku()),
                ("base", item.to_base_key()),
                ("pricing", item.to_match_key()),
                ("full", item.to_full_key()),
                ("variant", key),
            ):
                counts[label].add(value)
            n += 1
    result = {k: len(v) for k, v in counts.items()}
    print(n, result)
    assert n == 1024 and result == dict(sku=32, base=8, pricing=8, full=1024, variant=64)
    assert all(len(v) == 1 for v in (*forward.values(), *reverse.values()))
