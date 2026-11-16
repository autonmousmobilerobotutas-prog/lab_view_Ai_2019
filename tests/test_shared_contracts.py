"""Static smoke tests for the architecture contract (no LabVIEW installation)."""
import json
from pathlib import Path

import jsonschema

from labview_ai.contracts import BuildResult, GenerationRequest, PlanResult

ROOT = Path(__file__).resolve().parents[1]


def test_canonical_add_fixture_matches_v1_schema() -> None:
    schema = json.loads((ROOT / "schemas/vi-spec.v1.schema.json").read_text())
    example = json.loads((ROOT / "examples/add-two-numbers.v1.json").read_text())
    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.validate(example, schema)
    assert example["behavior"] == "build_only"


def test_contracts_distinguish_mock_from_real_generation() -> None:
    request = GenerationRequest(prompt="Create Add VI")
    plan = PlanResult(status="draft")
    mock = BuildResult(job_id="test-1", state="mock_only")
    assert request.target == "host"
    assert plan.spec is None
    assert mock.validation_level == "NONE"
    assert not mock.artifacts
