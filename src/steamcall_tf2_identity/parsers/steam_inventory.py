from __future__ import annotations

from collections.abc import Iterator
from typing import TypedDict

from steamcall_tf2_identity.model.item import Item
from steamcall_tf2_identity.parsers.base import _TypedParser
from steamcall_tf2_identity.parsers.econ import EconDescription, EconItem, EconParser, EconTag
from steamcall_tf2_identity.providers.base import SchemaProvider

from .helpers import parse_flag


class SteamInventoryAsset(TypedDict, total=False):
    appid: int
    contextid: str
    assetid: str
    classid: str
    instanceid: str
    amount: str


class SteamInventoryTag(TypedDict, total=False):
    category: str
    internal_name: str
    localized_category_name: str
    localized_tag_name: str
    color: str


class SteamInventoryDescriptionEntry(TypedDict, total=False):
    value: str
    color: str
    type: str
    name: str


class SteamInventoryDescription(TypedDict, total=False):
    appid: int
    classid: str
    instanceid: str
    currency: int
    background_color: str
    descriptions: list[SteamInventoryDescriptionEntry]
    icon_url: str
    icon_url_large: str
    market_hash_name: str
    market_name: str
    market_marketable_restriction: int
    market_tradable_restriction: int
    marketable: int
    name: str
    name_color: str
    sealed: bool
    sealed_type: str
    tags: list[SteamInventoryTag]
    tradable: int
    type: str


class SteamInventoryResponse(TypedDict, total=False):
    assets: list[SteamInventoryAsset]
    descriptions: list[SteamInventoryDescription]
    last_assetid: str
    more_items: int
    rwgrsn: int
    success: int
    total_inventory_count: int


class SteamInventoryParser(_TypedParser[SteamInventoryResponse, list[EconItem], None, list[Item]]):
    def __init__(self, schema: SchemaProvider):
        super().__init__(schema)
        self.econ_parser = EconParser(schema)

    @staticmethod
    def _description_key(classid: str | int, instanceid: str | int) -> tuple[str, str]:
        return str(classid), str(instanceid)

    @staticmethod
    def _normalize_tags(tags: list[SteamInventoryTag]) -> list[EconTag]:
        normalized: list[EconTag] = []
        for tag in tags:
            category = tag.get("category") or tag.get("localized_category_name")
            name = tag.get("localized_tag_name") or tag.get("internal_name")
            if category and name:
                normalized.append({"category": str(category), "name": str(name)})
        return normalized

    @staticmethod
    def _normalize_descriptions(
        descriptions: list[SteamInventoryDescriptionEntry],
    ) -> list[EconDescription]:
        normalized: list[EconDescription] = []
        in_case_effect_section = False
        for entry in descriptions:
            value = entry.get("value", "")
            if not isinstance(value, str):
                continue
            if value == "Case Global Unusual Effect(s)":
                in_case_effect_section = True
                continue
            if in_case_effect_section and value.startswith("★ Unusual Effect: "):
                continue
            parsed: EconDescription = {"value": value}
            color = entry.get("color")
            if isinstance(color, str):
                parsed["color"] = color
            entry_type = entry.get("type")
            if isinstance(entry_type, str):
                parsed["type"] = entry_type
            normalized.append(parsed)
        return normalized

    def _merge_asset_with_description(
        self,
        asset: SteamInventoryAsset,
        description: SteamInventoryDescription,
    ) -> EconItem:
        return {
            "appid": int(description.get("appid", asset.get("appid", 440))),
            "contextid": str(asset.get("contextid", "")) or None,
            "assetid": str(asset["assetid"]),
            "classid": str(asset.get("classid", "")) or None,
            "instanceid": str(asset.get("instanceid", "")) or None,
            "amount": asset.get("amount", "1"),
            "tradable": parse_flag(description.get("tradable", True)),
            "marketable": parse_flag(description.get("marketable", False)),
            "market_hash_name": (
                description.get("market_hash_name", "") or description.get("name", "")
            ),
            "icon_url": description.get("icon_url"),
            "icon_url_large": description.get("icon_url_large"),
            "name": description.get("name", ""),
            "name_color": description.get("name_color"),
            "background_color": description.get("background_color"),
            "type": description.get("type", ""),
            "tags": self._normalize_tags(description.get("tags", [])),
            "descriptions": self._normalize_descriptions(description.get("descriptions", [])),
        }

    def iter_econ_items(self, raw: SteamInventoryResponse) -> Iterator[EconItem]:
        if "success" in raw and raw["success"] != 1:
            raise ValueError("Unsuccessful inventory response")
        descriptions: dict[tuple[str, str], SteamInventoryDescription] = {}
        for desc in raw.get("descriptions", []):
            if desc.get("appid", 440) != 440:
                raise ValueError("Expected TF2 description")
            key = self._description_key(desc["classid"], desc["instanceid"])
            if key in descriptions and descriptions[key] != desc:
                raise ValueError("Conflicting descriptions")
            descriptions[key] = desc
        for asset in raw.get("assets", []):
            if asset.get("appid", 440) != 440:
                raise ValueError("Expected TF2 asset")
            key = self._description_key(asset["classid"], asset["instanceid"])
            description = descriptions.get(key)
            if description is None:
                raise KeyError(
                    "Missing description for "
                    f"classid={asset['classid']} instanceid={asset['instanceid']}"
                )
            yield self._merge_asset_with_description(asset, description)

    def extract(self, raw: SteamInventoryResponse) -> list[EconItem]:
        return list(self.iter_econ_items(raw))

    def parse(self, extracted: list[EconItem], context: None = None) -> list[Item]:
        return [self.econ_parser.parse_item(raw) for raw in extracted]

    def iter_items(self, raw: SteamInventoryResponse) -> Iterator[Item]:
        for econ_item in self.iter_econ_items(raw):
            yield self.econ_parser.parse_item(econ_item)
