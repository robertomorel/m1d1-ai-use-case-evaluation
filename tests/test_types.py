import dataclasses

import pytest

from support_assistant.types import Response, normalize


def test_normalize_lowercases_strips_accents_and_collapses_whitespace():
    assert normalize("I did NOT  receive my Café order!") == "i did not receive my cafe order!"


def test_normalize_trims_edges():
    assert normalize("  hello \n world  ") == "hello world"


def test_response_is_frozen():
    r = Response(text="hi", layer="rules", intent=None, sources=[], escalated=False, confidence=1.0)
    with pytest.raises(dataclasses.FrozenInstanceError):
        r.text = "changed"
