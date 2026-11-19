"""Explicit read-only remote retrieval into the existing PDF evidence index."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx

from .research import MAX_BYTES, ResearchError, ResearchStore

DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.readonly"
DRIVE_API = "https://www.googleapis.com/drive/v3/files"
FOLDER = "application/vnd.google-apps.folder"
PDF = "application/pdf"
NATIVE = {
    f"application/vnd.google-apps.{name}" for name in ("document", "spreadsheet", "presentation")
}
_ID = re.compile(r"[A-Za-z0-9_-]{1,200}")
_FILE_FIELDS = "id,name,mimeType,version,headRevisionId,modifiedTime,createdTime,size,hasAugmentedPermissions,capabilities(canDownload,canListChildren),trashed"
PUBLISHERS = {
    "www.ni.com": "National Instruments",
    "download.ni.com": "National Instruments",
    "knowledge.ni.com": "National Instruments",
    "www.studica.com": "Studica",
    "www.studica.co": "Studica",
    "docs.wsr.studica.com": "Studica",
    "docs.ros.org": "ROS documentation",
    "docs.nav2.org": "Nav2 documentation",
}
PUBLIC_REFERENCES = {
    "NI myRIO-1900 user guide (376047C)": "https://download.ni.com/support/manuals/376047c.pdf",
}


def _field(value, limit=200):
    return value[:limit] if isinstance(value, str) else ""


def _bounded_body(response, limit):
    body = bytearray()
    for chunk in response.iter_bytes(chunk_size=65536):
        body.extend(chunk)
        if len(body) > limit:
            raise ResearchError("The remote response exceeds the import limit.")
    return bytes(body)


def _file_id(value):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ResearchError("Invalid Drive file or folder identifier.")
    return value


def _public_host(url):
    if len(url) > 2000 or any(character.isspace() or ord(character) < 32 for character in url):
        raise ResearchError("Use an approved public HTTPS publisher URL.")
    try:
        address = urlsplit(url)
        if (
            address.scheme != "https"
            or address.hostname not in PUBLISHERS
            or address.username
            or address.password
            or address.port not in (None, 443)
            or address.query
            or address.fragment
            or "\\" in url
        ):
            raise ValueError
    except ValueError as exc:
        raise ResearchError(
            "Use an approved public HTTPS publisher URL without query parameters."
        ) from exc
    return address.hostname


class DriveSession:
    """Installed-app OAuth with session-only credentials and PKCE."""

    def __init__(self):
        self._credentials = None

    @property
    def connected(self):
        return self._credentials is not None

    def connect(self, config_path: Path):
        from google_auth_oauthlib.flow import InstalledAppFlow

        class BoundedFlow(InstalledAppFlow):
            def fetch_token(self, **kwargs):
                kwargs.setdefault("timeout", 12)
                return super().fetch_token(**kwargs)

        if self.connected:
            raise ResearchError("Disconnect before connecting another Google account.")
        try:
            with config_path.open("rb") as stream:
                config = json.loads(stream.read(32_769))
            installed = config["installed"]
            client_id, client_secret = installed["client_id"], installed["client_secret"]
            if not re.fullmatch(r"[A-Za-z0-9_-]+\.apps\.googleusercontent\.com", client_id):
                raise ValueError
            if not isinstance(client_secret, str) or not 1 <= len(client_secret) <= 300:
                raise ValueError
        except (OSError, KeyError, ValueError, TypeError) as exc:
            raise ResearchError("Choose a Google Cloud OAuth Desktop client JSON file.") from exc
        endpoints = {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://127.0.0.1"],
        }
        callback_logger = logging.getLogger("google_auth_oauthlib.flow")
        was_disabled = callback_logger.disabled
        callback_logger.disabled = True
        try:
            flow = BoundedFlow.from_client_config(
                {"installed": endpoints},
                scopes=[DRIVE_SCOPE],
                autogenerate_code_verifier=True,
            )
            flow.oauth2session.trust_env = False
            credentials = flow.run_local_server(
                host="127.0.0.1",
                port=0,
                timeout_seconds=90,
                authorization_prompt_message=None,
                success_message="Return to Robot Engineering Assistant.",
                prompt="consent",
            )
        except Exception:
            raise ResearchError(
                "Google sign-in failed or timed out. Check OAuth configuration and try again."
            ) from None
        finally:
            callback_logger.disabled = was_disabled
        granted = getattr(credentials, "granted_scopes", None)
        if not credentials.has_scopes([DRIVE_SCOPE]) or (
            granted is not None and DRIVE_SCOPE not in granted
        ):
            raise ResearchError("Read-only Drive access was not granted.")
        self._credentials = credentials

    def headers(self, *, refresh=False):
        credentials = self._credentials
        if credentials is None:
            raise ResearchError("Connect Google Drive for this session first.")
        if refresh or not credentials.valid:
            import requests
            from google.auth.transport.requests import Request

            class BoundedRequest(Request):
                def __call__(self, *args, **kwargs):
                    kwargs["timeout"] = 12
                    return super().__call__(*args, **kwargs)

            try:
                with requests.Session() as session:
                    session.trust_env = False
                    credentials.refresh(BoundedRequest(session=session))
            except Exception:
                raise ResearchError(
                    "Drive authorization could not be refreshed. Reconnect when online."
                ) from None
        return {"Authorization": f"Bearer {credentials.token}"}

    def disconnect(self, transport=None) -> bool:
        """Forget credentials even if Google revocation is unreachable."""
        credentials, self._credentials = self._credentials, None
        if credentials is None:
            return True
        token = credentials.refresh_token or credentials.token
        if not token:
            return True
        try:
            with httpx.Client(transport=transport, trust_env=False, timeout=8) as client:
                result = client.post("https://oauth2.googleapis.com/revoke", data={"token": token})
                return result.status_code == 200
        except httpx.HTTPError:
            return False


class DriveClient:
    def __init__(self, session, transport=None):
        self.session, self.transport = session, transport
        self.next_page = ""

    def _get(self, suffix="", *, params, limit):
        try:
            with httpx.Client(transport=self.transport, trust_env=False, timeout=15) as client:
                for refresh in (False, True):
                    headers = self.session.headers(refresh=refresh)
                    with client.stream(
                        "GET", DRIVE_API + suffix, params=params, headers=headers
                    ) as result:
                        if result.status_code == 401 and not refresh:
                            continue
                        if result.status_code in {401, 403, 404}:
                            raise ResearchError(
                                "Drive access was denied or the file is unavailable."
                            )
                        if result.status_code != 200:
                            raise ResearchError(
                                f"Drive request failed (HTTP {result.status_code})."
                            )
                        return _bounded_body(result, limit)
        except httpx.HTTPError as exc:
            raise ResearchError(
                "Drive is unreachable. Approved cached sources remain available."
            ) from exc
        raise ResearchError("Drive authorization expired. Reconnect and try again.")

    def _json(self, suffix="", **params):
        try:
            data = json.loads(self._get(suffix, params=params, limit=1_000_000))
            if not isinstance(data, dict):
                raise ValueError
            return data
        except (ValueError, UnicodeError) as exc:
            if isinstance(exc, ResearchError):
                raise
            raise ResearchError("Drive returned invalid metadata.") from exc

    def list_files(self, *, folder="", query="", page=""):
        terms = ["trashed = false"]
        if folder:
            terms.append(f"'{_file_id(folder)}' in parents")
        if query.strip():
            needle = query.strip()[:150].replace("\\", "\\\\").replace("'", "\\'")
            terms.append(f"(name contains '{needle}' or fullText contains '{needle}')")
        params = {
            "q": " and ".join(terms),
            "pageSize": 60,
            "fields": f"nextPageToken,files({_FILE_FIELDS})",
            "supportsAllDrives": "true",
            "includeItemsFromAllDrives": "true",
        }
        if page:
            params["pageToken"] = page
        result = self._json(**params)
        self.next_page = _field(result.get("nextPageToken"), 2000)
        return tuple(item for item in result.get("files", []) if isinstance(item, dict))

    def import_file(self, store: ResearchStore, file_id, *, sync_id="", **metadata):
        file_id = _file_id(file_id)
        prior = None
        if sync_id:
            prior = next((source for source in store.list_sources() if source.id == sync_id), None)
            if prior is None or prior.origin.get("key") != f"drive:{file_id}":
                raise ResearchError("Select the cached copy of this file to synchronize.")
        metadata_fields = self._json(f"/{file_id}", fields=_FILE_FIELDS, supportsAllDrives="true")
        if (
            metadata_fields.get("id") != file_id
            or metadata_fields.get("trashed")
            or metadata_fields.get("capabilities", {}).get("canDownload") is not True
        ):
            raise ResearchError("The selected Drive file is unavailable or cannot be downloaded.")
        kind = metadata_fields.get("mimeType")
        if kind == PDF:
            size = metadata_fields.get("size")
            if str(size).isdigit() and int(size) > MAX_BYTES:
                raise ResearchError("The selected Drive PDF exceeds the import limit.")
            raw = self._get(
                f"/{file_id}", params={"alt": "media", "supportsAllDrives": "true"}, limit=MAX_BYTES
            )
        elif kind in NATIVE:
            raw = self._get(f"/{file_id}/export", params={"mimeType": PDF}, limit=10 * 1024 * 1024)
        else:
            raise ResearchError(
                "Import a PDF or a Google Doc, Sheet, or Slide that Drive can export to PDF."
            )
        title = _field(metadata_fields.get("name")) or "Drive reference"
        origin = {
            "key": f"drive:{file_id}",
            "provider": "drive",
            "file_id": file_id,
            "url": f"https://drive.google.com/open?id={file_id}",
            "mime_type": kind,
            "created": _field(metadata_fields.get("createdTime")),
            "modified": _field(metadata_fields.get("modifiedTime")),
            "version": _field(metadata_fields.get("version")),
            "revision_id": _field(metadata_fields.get("headRevisionId")),
            "access": "Authorized to download when fetched",
        }
        if prior is not None:
            metadata = {key: getattr(prior, key) for key in ("component", "model", "publisher")}
            # A changed provider version must not inherit an earlier document revision label.
            if (
                prior.origin.get("version")
                and prior.origin["version"] == origin["version"]
                and prior.origin.get("modified") == origin["modified"]
            ):
                metadata["revision"] = prior.revision
        return store.import_snapshot(
            raw, filename=f"{title}.pdf", title=title, origin=origin, sync_id=sync_id, **metadata
        )


class PublicResearch:
    def __init__(self, transport=None):
        self.transport = transport

    def import_url(self, store: ResearchStore, url, **metadata):
        url = url.strip()
        try:
            with httpx.Client(transport=self.transport, trust_env=False, timeout=15) as client:
                for _ in range(5):
                    hostname = _public_host(url)
                    with client.stream("GET", url) as response:
                        if response.status_code in {301, 302, 303, 307, 308}:
                            url = urljoin(url, response.headers.get("location", ""))
                            continue
                        if response.status_code != 200:
                            raise ResearchError(
                                f"Publisher download failed (HTTP {response.status_code})."
                            )
                        raw = _bounded_body(response, MAX_BYTES)
                        origin = {
                            "key": f"web:{url}",
                            "provider": "web",
                            "url": url,
                            "modified": _field(response.headers.get("last-modified")),
                            "version": _field(response.headers.get("etag")),
                            "access": "Public publisher download",
                        }
                        return store.import_snapshot(
                            raw,
                            filename=Path(urlsplit(url).path).name or "reference.pdf",
                            publisher=PUBLISHERS[hostname],
                            origin=origin,
                            **metadata,
                        )
        except httpx.HTTPError as exc:
            raise ResearchError(
                "Publisher is unreachable. Cached sources remain available."
            ) from exc
        raise ResearchError("The publisher link redirected too many times.")
