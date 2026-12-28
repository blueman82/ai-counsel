"""Tests for the optional per-participant role."""
import pytest
from pydantic import ValidationError

from deliberation.engine import DeliberationEngine
from models.schema import Participant


def test_role_defaults_to_none():
    assert Participant(cli="openrouter", model="m").role is None


def test_role_length_limited():
    with pytest.raises(ValidationError):
        Participant(cli="openrouter", model="m", role="x" * 1001)


def test_no_role_leaves_prompt_unchanged():
    p = Participant(cli="openrouter", model="m")
    assert DeliberationEngine._apply_participant_role("base", p) == "base"


def test_blank_role_leaves_prompt_unchanged():
    p = Participant(cli="openrouter", model="m", role="   ")
    assert DeliberationEngine._apply_participant_role("base", p) == "base"


def test_role_appended_for_that_participant():
    p = Participant(cli="openrouter", model="m", role="Argue for tabs.")
    prompt = DeliberationEngine._apply_participant_role("base", p)
    assert prompt.startswith("base")
    assert "## Your Assigned Role" in prompt
    assert "Argue for tabs." in prompt


def test_role_accepted_by_mcp_tool_schema():
    import server

    variants = server._build_participant_variants()
    assert variants
    for variant in variants:
        assert "role" in variant["properties"]
