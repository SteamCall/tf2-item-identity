from __future__ import annotations


class TF2ItemsError(Exception):
    """Base exception for steamcall_tf2_identity."""


class ParseError(TF2ItemsError, ValueError):
    """Raised when input cannot be parsed."""


class KeyParseError(ParseError):
    """Raised when an internal key cannot be parsed."""


class SchemaLookupError(ParseError):
    """Raised when required schema lookups are missing."""
