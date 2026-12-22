from __future__ import annotations

from typing import TypeVar

from steamcall_tf2_identity.errors import ParseError
from steamcall_tf2_identity.model.item import Item
from steamcall_tf2_identity.providers.base import SchemaProvider

# Older integration wrappers re-export these names at import time.
RawT = TypeVar("RawT")
ExtractedT = TypeVar("ExtractedT")
ContextT = TypeVar("ContextT")


class _TypedParser[RawT, ExtractedT, ContextT, ResultT]:
    def __init__(self, schema: SchemaProvider):
        self.schema = schema

    def extract(
        self, raw: RawT
    ) -> ExtractedT | tuple[ExtractedT, ContextT]:  # pragma: no cover - abstract template
        raise NotImplementedError

    def parse(
        self, extracted: ExtractedT, context: ContextT | None = None
    ) -> ResultT:  # pragma: no cover
        raise NotImplementedError

    def parse_item(self, raw: RawT) -> ResultT:
        try:
            extracted = self.extract(raw)
            if isinstance(extracted, tuple) and len(extracted) == 2:
                return self.parse(extracted[0], extracted[1])
            return self.parse(extracted)
        except ParseError:
            raise
        except (KeyError, TypeError, ValueError, OverflowError, AttributeError) as exc:
            # Do not include an upstream value or a dynamically supplied field name.
            if isinstance(exc, KeyError):
                raise ParseError("Missing required input field") from None
            raise ParseError("Invalid item input") from None


class BaseParser(_TypedParser[RawT, ExtractedT, ContextT, Item]):
    """Single-item parser with the original three type parameters."""
