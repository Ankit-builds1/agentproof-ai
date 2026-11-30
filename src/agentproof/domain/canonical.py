"""RFC 8785 canonical JSON restricted to the replay-safe v1 value domain."""

import hashlib
import json
from typing import cast

import rfc8785

from agentproof.domain.errors import InvalidInput

type JsonScalar = str | int | bool | None
type JsonValue = JsonScalar | list[JsonValue] | dict[str, JsonValue]
type JsonObject = dict[str, JsonValue]

MAX_SAFE_INTEGER = 9_007_199_254_740_991
MAX_DEPTH = 32
MAX_REPORT_BYTES = 16 * 1024 * 1024


def _validate_value(value: object, depth: int, max_depth: int) -> None:
    if value is None or type(value) is bool:
        return
    if type(value) is int:
        if not -MAX_SAFE_INTEGER <= value <= MAX_SAFE_INTEGER:
            raise InvalidInput("JSON integer is outside the replay-safe range")
        return
    if type(value) is str:
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            raise InvalidInput("JSON contains invalid Unicode") from None
        return
    if type(value) not in (list, dict):
        raise InvalidInput("JSON contains an unsupported value type")
    if depth >= max_depth:
        raise InvalidInput("JSON exceeds the nesting limit")
    if isinstance(value, list):
        for item in value:
            _validate_value(item, depth + 1, max_depth)
    elif isinstance(value, dict):
        for key, item in value.items():
            if type(key) is not str:
                raise InvalidInput("JSON object keys must be strings")
            _validate_value(key, depth + 1, max_depth)
            _validate_value(item, depth + 1, max_depth)


def _unique_object(pairs: list[tuple[str, JsonValue]]) -> JsonObject:
    result: JsonObject = {}
    for key, value in pairs:
        if key in result:
            raise InvalidInput("JSON contains a duplicate object key")
        result[key] = value
    return result


def _integer_token(token: str) -> int:
    if len(token.lstrip("-")) > 16:
        raise InvalidInput("JSON integer is outside the replay-safe range")
    return int(token)


def _reject_number(_token: str) -> JsonValue:
    raise InvalidInput("JSON numbers must use integer tokens")


def parse_json(raw: bytes | str, *, max_bytes: int = MAX_REPORT_BYTES) -> JsonValue:
    """Read UTF-8 JSON without accepting duplicate keys or coercing numeric tokens."""
    try:
        data = raw.encode("utf-8") if isinstance(raw, str) else raw
        if len(data) > max_bytes:
            raise InvalidInput("JSON exceeds the byte limit")
        value = cast(
            JsonValue,
            json.loads(
                data.decode("utf-8"),
                object_pairs_hook=_unique_object,
                parse_int=_integer_token,
                parse_float=_reject_number,
                parse_constant=_reject_number,
            ),
        )
    except RecursionError:
        raise InvalidInput("JSON exceeds the nesting limit") from None
    except (UnicodeError, json.JSONDecodeError):
        raise InvalidInput("Expected a valid UTF-8 JSON document") from None
    _validate_value(value, 0, MAX_DEPTH)
    return value


def canonical_bytes(
    value: object, *, max_bytes: int = MAX_REPORT_BYTES, max_depth: int = MAX_DEPTH
) -> bytes:
    _validate_value(value, 0, max_depth)
    data = rfc8785.dumps(cast(JsonValue, value))
    if len(data) > max_bytes:
        raise InvalidInput("Canonical JSON exceeds the byte limit")
    return data


def bytes_digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def content_digest(value: object) -> str:
    return bytes_digest(canonical_bytes(value))
