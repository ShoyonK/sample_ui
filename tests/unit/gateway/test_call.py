"""Call (gateway/call.py): callbacks run once, and a bug in one isn't hidden. Found in the third review."""

import pytest

from sibench_ui.gateway.call import Call
from sibench_ui.gateway.errors import ApiError, ErrorCode


def test_an_api_error_raised_by_a_mapped_calls_callback_isnt_swallowed():
    """map() resolved inside its try, so an ApiError from a callback on the new call was caught and lost."""
    source: Call[int] = Call()

    def buggy(_):
        raise ApiError(ErrorCode.INTERNAL, "bug in a callback")
    source.map(lambda v: v + 1).then(buggy)
    with pytest.raises(ApiError, match="bug in a callback"):
        source.resolve(1)


def test_map_still_rejects_with_an_api_error_raised_by_its_function():
    source: Call[int] = Call()
    errors = []
    source.map(lambda v: (_ for _ in ()).throw(ApiError(ErrorCode.INVALID_PARAMS, "bad"))).then(None, errors.append)
    source.resolve(1)
    assert [e.message for e in errors] == ["bad"]


def test_a_callback_that_raises_leaves_no_callbacks_behind():
    call: Call[int] = Call()
    call.then(lambda _: 1 / 0)
    call.then(None, lambda e: None)
    with pytest.raises(ZeroDivisionError):
        call.resolve(1)
    assert call._on_ok == [] and call._on_err == []
