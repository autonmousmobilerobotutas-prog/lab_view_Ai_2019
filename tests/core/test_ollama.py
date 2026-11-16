import json

import httpx
import pytest

from labview_ai.contracts import GenerationRequest
from labview_ai.core.ollama import OllamaPlanner
from labview_ai.core.planner import OfflinePlanner


@pytest.mark.parametrize('url', ['https://127.0.0.1:11434', 'http://localhost:11434',
                                  'http://example.com', 'http://127.0.0.1.evil',
                                  'http://user@127.0.0.1', 'http://127.0.0.1/evil'])
def test_remote_rejected(url):
    with pytest.raises(ValueError):
        OllamaPlanner('local-model', base_url=url)


def test_unavailable():
    calls = []

    def fail(request):
        calls.append(request)
        raise httpx.ConnectError('offline', request=request)

    result = OllamaPlanner('local-model', transport=httpx.MockTransport(fail)).plan(
        GenerationRequest('Create Add VI'))
    assert result.status == 'blocked'
    assert result.diagnostics[0].startswith('OLLAMA_UNAVAILABLE:')
    assert len(calls) == 2


def test_valid_model_response():
    spec = OfflinePlanner().plan(GenerationRequest('Create Add VI')).spec

    def respond(request):
        body = json.loads(request.content)
        assert body['format']['properties']['behavior']['const'] == 'build_only'
        assert body['stream'] is False
        assert request.url.host == '127.0.0.1'
        return httpx.Response(200, json={'response': json.dumps(spec)})

    result = OllamaPlanner('local-model', transport=httpx.MockTransport(respond)).plan(
        GenerationRequest('Create Add VI'))
    assert result.status == 'valid'


@pytest.mark.parametrize('response', [
    httpx.Response(302, headers={'location': 'https://example.com'}),
    httpx.Response(200, json={'response': '{'}),
    httpx.Response(200, json={'response': 'null'}),
    httpx.Response(200, json={'response': []}),
    httpx.Response(200, content=b'x' * 262145),
])
def test_bad_model_response(response):
    result = OllamaPlanner('local-model', transport=httpx.MockTransport(lambda r: response)).plan(
        GenerationRequest('Create Add VI'))
    assert result.status == 'blocked' and result.spec is None


def test_unsafe_prompt_never_contacts_model():
    def fail(request):
        pytest.fail('Should not contact model')
    result = OllamaPlanner('local-model', transport=httpx.MockTransport(fail)).plan(
        GenerationRequest('Create Add VI and run shell'))
    assert result.status == 'blocked'


def test_invalid_port_rejected_at_construction():
    with pytest.raises(ValueError):
        OllamaPlanner('local-model', base_url='http://127.0.0.1:invalid')


def test_model_receives_exact_template():
    spec = OfflinePlanner().plan(GenerationRequest('Create Add VI')).spec

    def respond(request):
        body = json.loads(request.content)
        assert json.dumps(spec) in body['system']
        return httpx.Response(200, json={'response': json.dumps(spec)})

    assert OllamaPlanner('local-model', transport=httpx.MockTransport(respond)).plan(
        GenerationRequest('Create Add VI')).status == 'valid'
