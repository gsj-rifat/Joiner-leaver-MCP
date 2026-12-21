# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import pytest
from pydantic import ValidationError

from jml_mcp.core.entities.plan import StepKind
from jml_mcp.core.entities.proposal import Proposal, ProposalOutcome, ProposedStep


def test_a_proposal_round_trips_through_json() -> None:
    proposal = Proposal(
        outcome=ProposalOutcome.PLAN,
        steps=(ProposedStep(kind=StepKind.CREATE_USER, target="a.b@test.example.com", key=None),),
        message="",
    )
    assert Proposal.model_validate_json(proposal.model_dump_json()) == proposal


def test_every_field_is_required_in_the_json_schema() -> None:
    """Gemini branches the grammar on optional fields, so the model must always send all of them."""
    schema = Proposal.model_json_schema()
    assert set(schema["required"]) == {"outcome", "steps", "message"}
    assert set(schema["$defs"]["ProposedStep"]["required"]) == {"kind", "target", "key"}


def test_the_schema_offers_only_known_outcomes_and_step_kinds() -> None:
    defs = Proposal.model_json_schema()["$defs"]
    assert set(defs["ProposalOutcome"]["enum"]) == {"plan", "clarify", "reject"}
    assert set(defs["StepKind"]["enum"]) == {kind.value for kind in StepKind}
    assert "hard_delete" not in defs["StepKind"]["enum"]


def test_an_unknown_step_kind_is_rejected() -> None:
    with pytest.raises(ValidationError):
        ProposedStep.model_validate({"kind": "delete_user", "target": "x", "key": None})


def test_unknown_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        Proposal.model_validate({"outcome": "plan", "steps": [], "message": "", "approved": True})
