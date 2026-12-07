import pytest
from hypothesis import given
from hypothesis import strategies as st

from sibench_ui.core import bits
from sibench_ui.core.formatting import ValueFormat, format_field, format_value, parse_value


@given(value=st.integers(0, 2**32 - 1), lsb=st.integers(0, 31), data=st.data())
def test_insert_then_extract_returns_the_field_value(value, lsb, data):
    width = data.draw(st.integers(1, 32 - lsb))
    field_value = data.draw(st.integers(0, bits.mask(width)))
    assert bits.extract(bits.insert(value, lsb, width, field_value), lsb, width) == field_value


@given(value=st.integers(0, 2**32 - 1), lsb=st.integers(0, 28))
def test_insert_leaves_other_bits_untouched(value, lsb):
    result = bits.insert(value, lsb, 4, 0xA)
    outside = ~(0xF << lsb) & 0xFFFFFFFF
    assert result & outside == value & outside


def test_insert_rejects_values_wider_than_the_field():
    with pytest.raises(ValueError):
        bits.insert(0, 0, 2, 4)


@given(st.integers(0, 2**32 - 1))
def test_toggle_twice_is_identity(value):
    assert bits.toggle(bits.toggle(value, 7), 7) == value


@pytest.mark.parametrize("fmt", list(ValueFormat))
@given(value=st.integers(0, 2**32 - 1))
def test_format_then_parse_round_trips(fmt, value):
    assert parse_value(format_value(value, fmt), fmt) == value


@pytest.mark.parametrize("text, default, expected", [
    ("0x10", ValueFormat.DEC, 16),
    ("0b101", ValueFormat.HEX, 5),
    ("ff", ValueFormat.HEX, 255),
    ("10", ValueFormat.DEC, 10),
    ("0x0000_00FF", ValueFormat.HEX, 255),
])
def test_parse_value_understands_prefixes_and_the_selected_format(text, default, expected):
    assert parse_value(text, default) == expected


@pytest.mark.parametrize("text", ["", "  ", "-1", "0xZZ", "hello"])
def test_parse_value_rejects_bad_input_with_a_message(text):
    with pytest.raises(ValueError) as exc:
        parse_value(text)
    assert str(exc.value)


@pytest.mark.parametrize("value, fmt, width, expected", [
    (0xA, ValueFormat.HEX, 4, "0xA"),
    (0xA, ValueFormat.DEC, 4, "10"),
    (1, ValueFormat.BIN, 1, "0b1"),
    (2, ValueFormat.BIN, 2, "0b10"),
    (0xA5, ValueFormat.BIN, 8, "0b1010_0101"),
    (0x13C, ValueFormat.BIN, 9, "0b1_0011_1100"),
])
def test_format_field_follows_hex_dec_and_bin(value, fmt, width, expected):
    assert format_field(value, fmt, width) == expected
    assert parse_value(expected, fmt) == value


@pytest.mark.parametrize("text", ["0x-1", "0b-1", "0o-1", "-0x1", "1-"])
def test_a_minus_sign_after_the_prefix_is_still_negative(text):
    """Found in the third review: "0x-1" parsed as -1, and the action editor saved it."""
    with pytest.raises(ValueError, match="Negative"):
        parse_value(text)


def test_highlighted_code_keeps_every_character_around_unicode_line_breaks():
    """Found in the third review: offsets came from str.splitlines(), which also breaks at U+2028 and form feeds,
    unlike tokenize, so code after one was dropped or repeated."""
    from sibench_ui.core.highlight import _spans
    for code in ("x = '\u2028'\nprint(x)\n", "a = 1\n\x0cb = 2\nprint(a + b)\n"):
        assert "".join(text for _, text in _spans(code)) == code
