"""Explicit opt-in loopback inference. Never downloads or starts a model."""
import json
import math
from urllib.parse import urlsplit

import httpx

from labview_ai.contracts import GenerationRequest, PlanResult

from .planner import OfflinePlanner, check_request
from .validation import MAX_BYTES, SpecError, load_schema, strict_json, validate_spec


class OllamaPlanner:
    """PlannerPort with bounded attempts and untrusted, schema-constrained model output.

    Scope remains the approved Add prompts. A successful logical graph is not
    evidence of prompt fidelity or a native build. UI approval is still required.
    """

    def __init__(self, model: str, *, base_url: str = 'http://127.0.0.1:11434',
                 timeout: float = 10, retries: int = 1,
                 transport: httpx.BaseTransport | None = None):
        url = urlsplit(base_url)
        if url.port == 0:
            raise ValueError('Port must be between 1 and 65535.')
        if (url.scheme != 'http' or url.hostname != '127.0.0.1' or url.username
                or url.password or url.path not in ('', '/') or url.query or url.fragment):
            raise ValueError('Ollama requires an http://127.0.0.1 origin without credentials.')
        if not 0 < timeout <= 120 or not math.isfinite(timeout):
            raise ValueError('Timeout must be finite and between 0 and 120 seconds.')
        if type(retries) is not int or not 0 <= retries <= 2:
            raise ValueError('Retries must be an integer between 0 and 2.')
        if not isinstance(model, str) or not model.strip() or len(model) > 200:
            raise ValueError('Supply the name of an already installed local model.')
        self.model, self.base_url = model, base_url.rstrip('/')
        self.timeout, self.retries, self.transport = timeout, retries, transport

    def plan(self, request: GenerationRequest) -> PlanResult:
        if diagnostic := check_request(request):
            return PlanResult('blocked', diagnostics=(diagnostic,))
        try:
            schema = load_schema()
        except SpecError as exc:
            return PlanResult('blocked', diagnostics=(str(exc),))
        canonical = OfflinePlanner().plan(request)
        if canonical.spec is None:
            return canonical
        payload = {
            'model': self.model, 'stream': False, 'format': schema,
            'options': {'temperature': 0, 'num_predict': 4096},
            'system': ('Return only a host build_only VI spec with two DBL controls, '
                       'one numeric.add (x,y inputs; result output), and a DBL indicator. '
                       'Controls/indicators use value ports. No parameters or execution. '
                       'Reproduce this approved template exactly: ' + json.dumps(canonical.spec)),
            'prompt': request.prompt,
        }
        diagnostic = 'OLLAMA_UNAVAILABLE: Start Ollama with an already installed local model.'
        with httpx.Client(timeout=self.timeout, trust_env=False, follow_redirects=False,
                          transport=self.transport) as client:
            for _ in range(self.retries + 1):
                try:
                    with client.stream('POST', self.base_url + '/api/generate', json=payload) as response:
                        response.raise_for_status()
                        raw = bytearray()
                        for chunk in response.iter_bytes():
                            raw.extend(chunk)
                            if len(raw) > MAX_BYTES:
                                raise SpecError('RESOURCE_LIMIT', 'Model response exceeds 256 KiB.')
                    envelope = strict_json(raw.decode('utf-8'))
                    if not isinstance(envelope, dict) or not isinstance(envelope.get('response'), str):
                        raise SpecError('MODEL_RESPONSE', 'Expected an Ollama JSON response string.')
                    spec = validate_spec(envelope['response'])
                    # Do not let the model change the approved Add task into another graph.
                    for key in ('controls', 'indicators', 'nodes', 'connections', 'behavior', 'vi'):
                        if spec[key] != canonical.spec[key]:
                            raise SpecError('MODEL_SCOPE', 'Model graph must match the approved Add fixture.')
                    return PlanResult('valid', spec, (
                        'PLAN_ONLY: Native mapping UNVERIFIED pending Windows M0.',
                    ), (f'ollama:{self.model}', 'schema:1.0.0'))
                except (httpx.HTTPError, OSError):
                    diagnostic = 'OLLAMA_UNAVAILABLE: Check local service and installed model; no download attempted.'
                except (SpecError, UnicodeError, json.JSONDecodeError) as exc:
                    diagnostic = str(exc) if isinstance(exc, SpecError) else 'MODEL_RESPONSE: Invalid UTF-8/JSON.'
        return PlanResult('blocked', diagnostics=(diagnostic,))
