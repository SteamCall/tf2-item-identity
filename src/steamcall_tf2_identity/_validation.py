from steamcall_tf2_identity.errors import ParseError


def parse_amount(value: object, *, field: str = "amount", minimum: int = 0) -> int:
    if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 10:
        value = int(value)
    if type(value) is int and minimum <= value <= 4294967295:
        return value
    raise ParseError(f"Invalid unsigned integer for {field}")


def parse_flag(value: object) -> bool:
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    raise ParseError("Expected boolean or integer zero or one")
