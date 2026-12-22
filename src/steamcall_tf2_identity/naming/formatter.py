from __future__ import annotations

from steamcall_tf2_identity.codecs.keys import Keys
from steamcall_tf2_identity.codecs.sku import SKU
from steamcall_tf2_identity.enums import KILLSTREAK_TIER_NAMES, QUALITY_NAMES, WEAR_NAMES
from steamcall_tf2_identity.model.item import Item
from steamcall_tf2_identity.providers.base import SchemaProvider

_KILLSTREAK_KIT_TIER_BY_DEFINDEX = {
    6527: 1,
    6523: 2,
    6526: 3,
}

_KIT_FABRICATOR_TIER_BY_DEFINDEX = {
    20001: 1,
    20002: 2,
    20003: 3,
}


class NameFormatter:
    def __init__(self, schema: SchemaProvider):
        self.schema = schema

    def format_sku(self, sku: str, *, proper: bool = True, strict: bool = True) -> str:
        return self.format_name(SKU.from_string(sku, strict=strict), proper=proper)

    def format_key(self, key: str, *, proper: bool = True) -> str:
        return self.format_name(Keys.parse(key), proper=proper)

    def format_name(self, item: Item, proper: bool = True) -> str:
        schema_item = self.schema.get_schema_item_by_defindex(item.core.defindex)
        base_name = schema_item.item_name if schema_item else f"#{item.core.defindex}"
        parts: list[str] = []
        killstreak_tier = self._effective_killstreak_tier(item)

        if not item.core.tradable:
            parts.append("Non-Tradable")
        if not item.core.craftable:
            parts.append("Non-Craftable")
        if item.core.elevated_quality == 11:
            parts.append(QUALITY_NAMES[11])

        add_quality = True
        if item.core.quality == 6:
            add_quality = False
        elif item.core.quality == 15:
            add_quality = False
        elif item.core.quality == 5 and item.core.effect_id is not None:
            add_quality = False
        elif item.core.defindex == 9258:
            add_quality = False
        elif item.core.elevated_quality == item.core.quality:
            add_quality = False

        if add_quality:
            quality_name = self._quality_name(item.core.quality)
            parts.append(quality_name)

        if item.core.effect_id is not None:
            effect_name = (
                self.schema.get_effect_by_id(item.core.effect_id) or f"Effect {item.core.effect_id}"
            )
            parts.append(effect_name)
        if item.core.festivized:
            parts.append("Festivized")
        if killstreak_tier:
            parts.append(KILLSTREAK_TIER_NAMES[killstreak_tier])
        if item.core.australium:
            parts.append("Australium")
        if item.core.paintkit_id is not None:
            paintkit = (
                self.schema.get_paintkit_by_id(item.core.paintkit_id)
                or f"Paintkit {item.core.paintkit_id}"
            )
            parts.append(paintkit)

        special_tail = self._format_special_tail(item, base_name, killstreak_tier)
        if special_tail is not None:
            parts.append(special_tail)
        else:
            if item.core.target_defindex is not None:
                parts.append(self._schema_item_name(item.core.target_defindex))
            if item.core.output_quality is not None and item.core.output_quality != 6:
                parts.append(self._quality_name(item.core.output_quality))
            if item.core.output_defindex is not None:
                parts.append(self._schema_item_name(item.core.output_defindex))
            if proper and schema_item and schema_item.proper_name and not parts:
                parts.append("The")
            parts.append(base_name)
        name = " ".join(parts)

        if item.core.wear is not None:
            wear_name = WEAR_NAMES.get(item.core.wear, f"Wear {item.core.wear}")
            name += f" ({wear_name})"
        if item.core.crate_series is not None:
            name += f" #{item.core.crate_series}"
        return name

    def _effective_killstreak_tier(self, item: Item) -> int:
        if item.core.killstreak_tier:
            return int(item.core.killstreak_tier)
        if item.core.defindex in _KILLSTREAK_KIT_TIER_BY_DEFINDEX:
            return _KILLSTREAK_KIT_TIER_BY_DEFINDEX[item.core.defindex]
        if item.core.defindex in _KIT_FABRICATOR_TIER_BY_DEFINDEX:
            return _KIT_FABRICATOR_TIER_BY_DEFINDEX[item.core.defindex]
        if item.core.output_defindex in _KILLSTREAK_KIT_TIER_BY_DEFINDEX:
            return _KILLSTREAK_KIT_TIER_BY_DEFINDEX[item.core.output_defindex]
        return 0

    def _quality_name(self, quality: int) -> str:
        return self.schema.get_quality_by_id(quality) or QUALITY_NAMES.get(
            quality, f"Quality {quality}"
        )

    def _schema_item_name(self, defindex: int) -> str:
        schema_item = self.schema.get_schema_item_by_defindex(defindex)
        return schema_item.item_name if schema_item else f"#{defindex}"

    def _format_special_tail(self, item: Item, base_name: str, killstreak_tier: int) -> str | None:
        target_name = (
            self._schema_item_name(item.core.target_defindex)
            if item.core.target_defindex is not None
            else None
        )
        output_name = (
            self._schema_item_name(item.core.output_defindex)
            if item.core.output_defindex is not None
            else None
        )
        if target_name is not None and target_name in base_name:
            if base_name.endswith(" Unusualifier"):
                return base_name
            if base_name.endswith(" Strangifier"):
                return base_name
            if base_name.endswith(" Strangifier Chemistry Set"):
                return base_name

        if item.core.defindex == 9258 and target_name is not None:
            return f"{target_name} Unusualifier"
        if item.core.defindex == 6522 and target_name is not None:
            return f"{target_name} Strangifier"
        if item.core.defindex == 20005 and target_name is not None:
            return f"{target_name} Strangifier Chemistry Set"
        if item.core.defindex in _KILLSTREAK_KIT_TIER_BY_DEFINDEX and target_name is not None:
            return f"{target_name} Kit"
        if item.core.defindex in _KIT_FABRICATOR_TIER_BY_DEFINDEX and target_name is not None:
            return f"{target_name} Kit Fabricator"
        if item.core.defindex == 20006 and output_name is not None:
            if item.core.output_quality is not None and item.core.output_quality != 6:
                return f"{self._quality_name(item.core.output_quality)} {output_name} Chemistry Set"
            return f"{output_name} Chemistry Set"
        return None
