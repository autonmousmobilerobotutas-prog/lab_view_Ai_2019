"""Deterministic fixture planner implementing the frozen PlannerPort."""
from labview_ai.contracts import GenerationRequest, PlanResult
from labview_ai.resources import load_json

from .registry import REVISION
from .validation import SpecError, validate_spec

PROMPTS = frozenset({
    'create add vi',
    'create a vi to add two dbl inputs',
    'create a vi with two numeric controls and a numeric indicator that displays their sum',
    'add two numbers',
    'create a vi to add two numbers',
})


def check_request(request: GenerationRequest) -> str | None:
    if request.target != 'host':
        return 'TARGET_UNSUPPORTED: Select host; other targets require verified mappings.'
    if request.project_path is not None:
        return 'PROJECT_UNSUPPORTED: Existing project editing is not supported.'
    if not isinstance(request.prompt, str) or len(request.prompt) > 4096:
        return 'PROMPT_LIMIT: Supply a text prompt of at most 4096 characters.'
    if ' '.join(request.prompt.lower().split()).rstrip('.') not in PROMPTS:
        return 'UNSUPPORTED_REQUEST: Supported request: Create a VI to add two DBL inputs.'
    return None


class OfflinePlanner:
    """Only exact, normalized approved prompt fixtures are accepted; no model needed."""

    def plan(self, request: GenerationRequest) -> PlanResult:
        if diagnostic := check_request(request):
            return PlanResult('blocked', diagnostics=(diagnostic,))
        try:
            spec = validate_spec(load_json('add-two-numbers.v1.json'))
        except OSError:
            return PlanResult('blocked', diagnostics=('FIXTURE_UNAVAILABLE: Restore canonical Add fixture.',))
        except SpecError as exc:
            return PlanResult('blocked', diagnostics=(str(exc),))
        return PlanResult('valid', spec, (
            'PLAN_ONLY: Logical spec validated; native mapping UNVERIFIED pending Windows M0.',
        ), ('template:examples/add-two-numbers.v1.json', REVISION))
