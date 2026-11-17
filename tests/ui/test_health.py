"""Offline / missing-Ollama states and platform capability messaging."""
from __future__ import annotations

from fakes import FakeProbe
from qtutil import wait_until

from labview_ai.ui.health import NullProbe, OllamaProbe, OllamaStatus, current_capability


def test_capability_is_honest_on_every_platform() -> None:
    linux = current_capability("Linux")
    assert linux.native_build_supported is False
    assert "UNAVAILABLE on this platform" in linux.summary

    windows = current_capability("Windows")
    assert windows.native_build_supported is False
    assert "UNVERIFIED" in windows.summary

    other = current_capability("Darwin")
    assert other.native_build_supported is False
    assert "UNVERIFIED" in other.summary


def test_null_probe_performs_no_io() -> None:
    status = NullProbe().probe()
    assert status.state == "unknown"
    assert status.reachable is False


def test_ollama_probe_reports_not_running_without_raising(monkeypatch) -> None:
    import urllib.error

    def _raise(*args, **kwargs):
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr("urllib.request.urlopen", _raise)
    status = OllamaProbe().probe(timeout=0.1)
    assert status.state == "not_running"
    assert "not running" in status.detail


def test_reachable_ollama_is_reported_with_model_count(monkeypatch) -> None:
    class _Response:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return b'{"models": [{"name": "local-model"}]}'

    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: _Response())
    status = OllamaProbe().probe(timeout=0.1)
    assert status.state == "reachable"
    assert "1 local model" in status.detail


def test_reachable_probe_updates_banner_and_status_label(make_window) -> None:
    probe = FakeProbe(OllamaStatus("reachable", "Ollama reachable at 127.0.0.1:11434 (1 local model(s) listed)."))
    window = make_window(probe=probe, probe_on_start=True)
    assert wait_until(lambda: "reachable" in window.ollama_label.text())
    banner = window.chat_panel.banner.text()
    assert "fake planner (test)" in banner
    assert "reachable" in banner


def test_manual_refresh_reprobes(make_window) -> None:
    probe = FakeProbe()
    window = make_window(probe=probe, probe_on_start=True)
    assert wait_until(lambda: probe.calls >= 1)
    assert wait_until(lambda: window.refresh_button.isEnabled())
    window.refresh_button.click()
    assert wait_until(lambda: probe.calls >= 2)
