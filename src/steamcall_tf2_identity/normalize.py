from __future__ import annotations

from dataclasses import replace

from steamcall_tf2_identity.model.item import Item, ItemExtra
from steamcall_tf2_identity.policies import POLICIES, PRICING, MatchPolicy

_EMPTY = ItemExtra()


def get_policy(policy: str | MatchPolicy | None) -> MatchPolicy:
    if policy is None:
        return PRICING
    if isinstance(policy, MatchPolicy):
        return policy
    try:
        return POLICIES[policy]
    except KeyError as exc:
        raise ValueError(f"Unknown match policy: {policy}") from exc


def normalize_item(item: Item, policy: str | MatchPolicy | None = None) -> Item:
    resolved = get_policy(policy)
    core = item.core
    extra = item.extra
    meta = item.meta

    if not resolved.include_craftable and not core.craftable:
        core = replace(core, craftable=True)
    if not resolved.include_tradable and not core.tradable:
        core = replace(core, tradable=True)

    craft_number = extra.craft_number
    if not resolved.include_craft_number:
        craft_number = None
    elif resolved.low_craft_max is not None and craft_number is not None:
        if craft_number > resolved.low_craft_max:
            craft_number = None

    extra = (
        _EMPTY
        if resolved is PRICING or extra is _EMPTY
        else ItemExtra(
            paint_id=extra.paint_id if resolved.include_paint else None,
            spells=extra.spells if resolved.include_spells else (),
            strange_parts=extra.strange_parts if resolved.include_strange_parts else (),
            sheen_id=extra.sheen_id if resolved.include_sheen else None,
            killstreaker_id=extra.killstreaker_id if resolved.include_killstreaker else None,
            craft_number=craft_number,
            uses_remaining=extra.uses_remaining if resolved.include_uses else None,
            uses_total=extra.uses_total if resolved.include_uses else None,
            recipe_inputs=extra.recipe_inputs if resolved.include_recipe_inputs else (),
            quantity=extra.quantity if resolved.include_quantity else 1,
        )
    )

    if not resolved.include_custom_text and (
        meta.custom_name is not None or meta.custom_description is not None
    ):
        meta = replace(meta, custom_name=None, custom_description=None)
    if not resolved.include_asset_id and meta.asset_id is not None:
        meta = replace(meta, asset_id=None)

    if core is item.core and extra == item.extra and meta is item.meta:
        return item
    return Item(core=core, extra=extra, meta=meta)
