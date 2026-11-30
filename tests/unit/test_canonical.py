import pytest


def test_jcs_sorts_names_by_utf16_and_preserves_unicode():
    from agentproof.domain.canonical import canonical_bytes

    assert canonical_bytes({"\ue000": 2, "\U00010000": 1}) == '{"𐀀":1,"":2}'.encode()


def test_sha256_is_order_independent_and_has_the_expected_digest():
    from agentproof.domain.canonical import content_digest

    assert content_digest({"b": 2, "a": 1}) == (
        "sha256:43258cff783fe7036d8a43033f830adfc60ec037382473548ac742b888292777"
    )


@pytest.mark.parametrize(
    "raw",
    [
        b'{"nested":{"value":1,"value":2}}',
        b'{"nested":[1.0]}',
        b'{"nested":[1e0]}',
        b'{"nested":[NaN]}',
        b'{"nested":[Infinity]}',
        b'{"nested":[9007199254740992]}',
        b'{"nested":[-9007199254740992]}',
        b'{"value":"\\ud800"}',
        b'{"value":"\xff"}',
        b"\xef\xbb\xbf{}",
    ],
)
def test_incompatible_raw_json_is_rejected(raw):
    from agentproof.domain.canonical import parse_json
    from agentproof.domain.errors import InvalidInput

    with pytest.raises(InvalidInput) as error:
        parse_json(raw)
    assert error.value.code == "invalid_input"


def test_bounds_are_enforced_before_decoding_unbounded_documents():
    from agentproof.domain.canonical import parse_json
    from agentproof.domain.errors import InvalidInput

    with pytest.raises(InvalidInput, match="byte limit"):
        parse_json(b'{"a":1}', max_bytes=3)
    with pytest.raises(InvalidInput, match="nesting"):
        parse_json(b"[" * 33 + b"0" + b"]" * 33)


def test_valid_nested_values_and_integer_boundaries_round_trip():
    from agentproof.domain.canonical import canonical_bytes, parse_json

    value = {"config": [None, True, -9007199254740991, 9007199254740991, "1.50"]}
    assert parse_json(canonical_bytes(value)) == value


@pytest.mark.parametrize("value", [1.5, {1: "x"}, {"a": (1,)}, {"x": "\ud800"}])
def test_python_values_are_not_coerced(value):
    from agentproof.domain.canonical import canonical_bytes
    from agentproof.domain.errors import InvalidInput

    with pytest.raises(InvalidInput):
        canonical_bytes(value)
