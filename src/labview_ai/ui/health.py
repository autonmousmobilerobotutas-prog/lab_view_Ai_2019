"""Local-only status probes: loopback Ollama reachability and platform capability.

Hard rule 8 of AGENTS.md allows explicit loopback calls to a local Ollama
server. Nothing here touches the public internet, and no probe runs unless the
UI asks for one (startup refresh or the "Refresh status" button).

The probe is injected as a small protocol so tests can substitute a fake
without any socket I/O.
"""
from __future__ import annotations

import json
import platform
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Protocol

OLLAMA_ENDPOINT = "http://127.0.0.1:11434"
OLLAMA_TAGS_URL = OLLAMA_ENDPOINT + "/api/tags"

OllamaState = str  # "unknown" | "reachable" | "not_running" | "error"


@dataclass(frozen=True)
class OllamaStatus:
    state: OllamaState
    detail: str

    @property
    def reachable(self) -> bool:
        return self.state == "reachable"


class HealthProbe(Protocol):
    """Anything that can report the local Ollama status."""

    def probe(self, timeout: float = 1.5) -> OllamaStatus: ...


class OllamaProbe:
    """Probe the loopback Ollama HTTP API with a short timeout."""

    def __init__(self, endpoint: str = OLLAMA_ENDPOINT) -> None:
        self._endpoint = endpoint

    def probe(self, timeout: float = 1.5) -> OllamaStatus:
        url = f"{self._endpoint.rstrip('/')}/api/tags"
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:  # noqa: S310
                payload = response.read()
        except urllib.error.HTTPError as exc:
            return OllamaStatus(
                "error",
                f"Ollama answered HTTP {exc.code} at {self._endpoint} — check the install.",
            )
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return OllamaStatus(
                "not_running",
                f"Ollama is not running at {self._endpoint} ({exc.__class__.__name__}). "
                "Planning falls back to the offline template demo (not AI).",
            )
        try:
            data = json.loads(payload)
            models = data.get("models", []) if isinstance(data, dict) else []
            count = len(models) if isinstance(models, list) else 0
        except ValueError:
            count = 0
        return OllamaStatus(
            "reachable",
            f"Ollama reachable at {self._endpoint} ({count} local model(s) listed).",
        )


class NullProbe:
    """Probe used in smoke mode: performs no I/O at all."""

    def probe(self, timeout: float = 1.5) -> OllamaStatus:
        return OllamaStatus("unknown", "Status refresh skipped (no probe requested).")


@dataclass(frozen=True)
class PlatformCapability:
    system: str
    native_build_supported: bool
    summary: str


def current_capability(system: str | None = None) -> PlatformCapability:
    """Describe whether native VI generation could even be attempted here."""
    from labview_ai.ui.states import platform_native_build_note

    name = system or platform.system()
    return PlatformCapability(
        system=name,
        native_build_supported=False,  # unverified everywhere until Agent B proves M0
        summary=platform_native_build_note(name),
    )
