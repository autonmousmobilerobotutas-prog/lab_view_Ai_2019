"""Local history must survive restart without becoming an execution channel."""
from concurrent.futures import ThreadPoolExecutor

import pytest


def test_sessions_and_plain_text_messages_survive_restart(tmp_path):
    from labview_ai.workspace import SessionStore

    path = tmp_path / "private" / "sessions.sqlite3"
    store = SessionStore(path)
    ident = store.create_session("Motor placement")
    store.append_message(ident, "user", "<script>run()</script> ' ; DROP TABLE sessions;")
    store.append_message(ident, "assistant", "Proposed only; dimensions unknown.")
    reopened = SessionStore(path)
    assert reopened.list_sessions()[0].id == ident
    assert reopened.list_sessions()[0].title == "Motor placement"
    messages = reopened.messages(ident)
    assert [m.role for m in messages] == ["user", "assistant"]
    assert messages[0].text == "<script>run()</script> ' ; DROP TABLE sessions;"
    assert not hasattr(messages[0], "approved")


def test_message_appends_are_atomic_across_workers(tmp_path):
    from labview_ai.workspace import SessionStore

    store = SessionStore(tmp_path / "history.db")
    ident = store.create_session("Parallel")
    with ThreadPoolExecutor(max_workers=4) as executor:
        list(executor.map(lambda i: store.append_message(ident, "user", str(i)), range(16)))
    assert {m.text for m in store.messages(ident)} == {str(i) for i in range(16)}


def test_missing_sessions_and_invalid_values_do_not_mutate_history(tmp_path):
    from labview_ai.workspace import SessionStore

    store = SessionStore(tmp_path / "history.db")
    ident = store.create_session("Valid")
    for title in ("", " " * 3, "x" * 201, None):
        with pytest.raises(ValueError):
            store.create_session(title)
    for role, text in (("tool", "run"), ("user", ""), ("user", "x" * 65537)):
        with pytest.raises(ValueError):
            store.append_message(ident, role, text)
    with pytest.raises(ValueError):
        store.append_message("missing", "user", "hello")
    with pytest.raises(ValueError):
        store.messages("missing")
    for limit in (0, -1, True, 1001):
        with pytest.raises(ValueError):
            store.list_sessions(limit=limit)
    assert store.messages(ident) == ()
    assert len(store.list_sessions()) == 1


def test_latest_activity_orders_recent_sessions(tmp_path):
    from labview_ai.workspace import SessionStore

    store = SessionStore(tmp_path / "history.db")
    first = store.create_session("First")
    store.create_session("Second")
    store.append_message(first, "user", "New activity")
    assert store.list_sessions(limit=1)[0].id == first


def test_recent_history_orders_writes_at_identical_clock_times(tmp_path, monkeypatch):
    from datetime import datetime, timezone

    from labview_ai import workspace

    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 11, 19, tzinfo=timezone.utc)

    monkeypatch.setattr(workspace, "datetime", FixedClock)
    history = workspace.SessionStore(tmp_path / "history.db")
    first = history.create_session("First")
    second = history.create_session("Second")
    assert history.list_sessions(limit=1)[0].id == second
    history.append_message(first, "user", "Latest activity")
    assert history.list_sessions(limit=1)[0].id == first


def test_foreign_database_is_not_silently_reinitialized(tmp_path):
    import sqlite3

    from labview_ai.workspace import SessionStore

    path = tmp_path / "history.db"
    with sqlite3.connect(path) as db:
        db.execute("PRAGMA user_version=99")
    with pytest.raises(ValueError, match="version"):
        SessionStore(path)
