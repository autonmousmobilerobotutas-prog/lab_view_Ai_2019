import json
from types import SimpleNamespace

import httpx
import pytest
from test_research import pdf_bytes

from labview_ai.robot.remote_research import DRIVE_SCOPE, DriveClient, DriveSession, PublicResearch
from labview_ai.robot.research import ResearchError, ResearchStore


class Session:
    def headers(self, *, refresh=False):
        return {"Authorization": "Bearer renewed" if refresh else "Bearer fixture"}


def test_drive_selection_refresh_export_sync_and_offline_query(tmp_path):
    voltage = "12 V"
    requests = []

    def response(request):
        requests.append(request)
        if request.headers.get("authorization") == "Bearer fixture":
            return httpx.Response(401)
        if request.url.path.endswith("/files"):
            assert "'folder1' in parents" in request.url.params["q"]
            return httpx.Response(200, json={"files": [{"id": "doc1", "name": "Manual"}]})
        if request.url.path.endswith("/export"):
            assert request.url.params["mimeType"] == "application/pdf"
            return httpx.Response(200, content=pdf_bytes([f"Rated voltage: {voltage}"]))
        return httpx.Response(
            200,
            json={
                "id": "doc1",
                "name": "Manual",
                "mimeType": "application/vnd.google-apps.document",
                "version": voltage,
                "modifiedTime": "2026-11-19T00:00:00Z",
                "capabilities": {"canDownload": True},
            },
        )

    store = ResearchStore(tmp_path / "private.sqlite3")
    drive = DriveClient(Session(), httpx.MockTransport(response))
    (item,) = drive.list_files(folder="folder1")
    assert not any(request.url.path.endswith("/export") for request in requests)
    first = drive.import_file(store, item["id"], component="drive_motors", model="62688")
    assert "12 V" in store.answer("rated voltage")
    voltage = "24 V"
    with pytest.raises(ResearchError, match="already"):
        drive.import_file(store, item["id"])
    updated = drive.import_file(store, item["id"], sync_id=first.id)
    assert updated.id == first.id and updated.component == "drive_motors"
    offline = ResearchStore(store.path).answer("rated voltage")
    assert "24 V" in offline and "12 V" not in offline and "drive.google.com" in offline
    assert len(store.list_sources()) == 1


@pytest.mark.parametrize("status", [200, 503])
def test_disconnect_drops_tokens_even_if_revocation_fails(status):
    session = DriveSession()
    session._credentials = SimpleNamespace(refresh_token="fixture-refresh", token="fixture-access")

    def response(request):
        assert str(request.url) == "https://oauth2.googleapis.com/revoke"
        assert b"token=fixture-refresh" == request.content
        return httpx.Response(status)

    assert session.disconnect(httpx.MockTransport(response)) is (status == 200)
    assert not session.connected
    with pytest.raises(ResearchError, match="Connect"):
        session.headers()


def test_desktop_oauth_pins_google_endpoints_and_uses_pkce(tmp_path, monkeypatch):
    from google_auth_oauthlib.flow import InstalledAppFlow

    config = tmp_path / "oauth-fixture.json"
    config.write_text(
        json.dumps(
            {
                "installed": {
                    "client_id": "fixture.apps.googleusercontent.com",
                    "client_secret": "test-only",
                    "token_uri": "https://example.invalid/never-send",
                }
            }
        ),
        encoding="utf-8",
    )
    session = DriveSession()

    def browser(flow, **options):
        assert options["host"] == "127.0.0.1" and options["port"] == 0
        assert options["timeout_seconds"] == 90
        assert flow.client_config["token_uri"] == "https://oauth2.googleapis.com/token"
        url, state = flow.authorization_url()
        assert "code_challenge_method=S256" in url and state
        return SimpleNamespace(
            has_scopes=lambda scopes: scopes == [DRIVE_SCOPE], valid=True, token="fixture-token"
        )

    monkeypatch.setattr(InstalledAppFlow, "run_local_server", browser)
    session.connect(config)
    assert session.headers() == {"Authorization": "Bearer fixture-token"}
    assert sorted(path.name for path in tmp_path.iterdir()) == ["oauth-fixture.json"]


def test_drive_permission_denial_never_downloads(tmp_path):
    requested = []

    def response(request):
        requested.append(request)
        return httpx.Response(
            200,
            json={
                "id": "doc1",
                "mimeType": "application/pdf",
                "capabilities": {"canDownload": False},
            },
        )

    drive = DriveClient(Session(), httpx.MockTransport(response))
    store = ResearchStore(tmp_path / "private.sqlite3")
    with pytest.raises(ResearchError, match="cannot be downloaded"):
        drive.import_file(store, "doc1")
    assert len(requested) == 1 and "alt" not in requested[0].url.params
    assert not store.list_sources()


def test_public_import_records_final_url_and_denies_unapproved_redirect(tmp_path):
    def response(request):
        if request.url.path == "/blocked.pdf":
            return httpx.Response(302, headers={"Location": "https://localhost/private.pdf"})
        if request.url.path == "/start.pdf":
            return httpx.Response(302, headers={"Location": "https://download.ni.com/end.pdf"})
        assert not request.headers.get("authorization")
        return httpx.Response(200, content=pdf_bytes(["Rated voltage: 12 V"]))

    store = ResearchStore(tmp_path / "sources.sqlite3")
    public = PublicResearch(httpx.MockTransport(response))
    source = public.import_url(store, "https://www.ni.com/start.pdf", revision="C")
    assert source.publisher == "National Instruments"
    assert "https://download.ni.com/end.pdf" in store.answer("rated voltage")
    with pytest.raises(ResearchError, match="approved"):
        public.import_url(store, "https://www.ni.com/blocked.pdf")
    assert len(store.list_sources()) == 1
