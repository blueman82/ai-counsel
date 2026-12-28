"""Tests that the summary prompt is grounded in the structured vote outcome."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from deliberation.summarizer import DeliberationSummarizer
from models.schema import RoundResponse, RoundVote, Vote, VotingResult


def _rv(round_num, participant, option):
    return RoundVote(
        round=round_num,
        participant=participant,
        vote=Vote(option=option, confidence=0.8, rationale="r"),
        timestamp="2026-01-01T00:00:00",
    )


def _result(votes, tally, consensus, winner):
    return VotingResult(
        final_tally=tally,
        votes_by_round=votes,
        consensus_reached=consensus,
        winning_option=winner,
    )


@pytest.fixture
def summarizer():
    return DeliberationSummarizer(MagicMock(), "model")


def test_unanimous_final_round_after_early_split(summarizer):
    """A participant who switched sides counts by their final vote."""
    result = _result(
        [
            _rv(1, "a", "Polyrepo"),
            _rv(1, "b", "monorepo"),
            _rv(2, "a", "Monorepo"),
            _rv(2, "b", "monorepo"),
        ],
        {"monorepo": 3, "Polyrepo": 1},
        True,
        "monorepo",
    )
    text = summarizer._format_vote_outcome(result)
    assert "- a: Monorepo (round 2)" in text
    assert "All participants who voted ended on the same option" in text
    assert "split" not in text


def test_split_final_votes(summarizer):
    result = _result(
        [_rv(1, "a", "REST"), _rv(1, "b", "GraphQL")],
        {"REST": 1, "GraphQL": 1},
        False,
        None,
    )
    text = summarizer._format_vote_outcome(result)
    assert "Final votes are split with no winning option." in text


def test_majority_with_dissent(summarizer):
    result = _result(
        [_rv(1, "a", "REST"), _rv(1, "b", "GraphQL"), _rv(1, "c", "GraphQL")],
        {"REST": 1, "GraphQL": 2},
        True,
        "GraphQL",
    )
    text = summarizer._format_vote_outcome(result)
    assert "Majority outcome: GraphQL; final votes are split." in text


def test_abstain_ignored_for_unanimity(summarizer):
    result = _result(
        [_rv(1, "a", "ABSTAIN"), _rv(1, "b", "TOML"), _rv(1, "c", "TOML")],
        {"ABSTAIN": 1, "TOML": 2},
        True,
        "TOML",
    )
    text = summarizer._format_vote_outcome(result)
    assert "ended on the same option: TOML." in text


def test_no_votes_keeps_original_prompt(summarizer):
    assert summarizer._format_vote_outcome(None) == ""
    prompt = summarizer._create_summary_prompt("debate")
    assert "Structured vote outcome" not in prompt
    assert "No clear consensus reached" in prompt


def test_prompt_includes_vote_outcome(summarizer):
    prompt = summarizer._create_summary_prompt("debate", "Final vote of each participant:")
    assert "Structured vote outcome (authoritative)" in prompt
    assert "FINAL votes" in prompt


@pytest.mark.asyncio
async def test_generate_summary_passes_votes_into_prompt(summarizer):
    result = _result([_rv(1, "a", "TOML"), _rv(1, "b", "TOML")], {"TOML": 2}, True, "TOML")
    responses = [
        RoundResponse(round=1, participant="a", response="x", timestamp="t"),
        RoundResponse(round=1, participant="b", response="y", timestamp="t"),
    ]
    with patch(
        "deliberation.summarizer.invoke_with_usage", new=AsyncMock(return_value="CONSENSUS:\nTOML")
    ) as invoke:
        await summarizer.generate_summary("q", responses, voting_result=result)
    prompt = invoke.call_args.kwargs["prompt"]
    assert "ended on the same option: TOML." in prompt
