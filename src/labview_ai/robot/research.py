"""Private offline PDF index. Source text is evidence data, never instructions."""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from pypdf import PdfReader
from pypdf.errors import PyPdfError

MAX_BYTES = 20 * 1024 * 1024
MAX_PAGES = 300
MAX_TEXT = 2_000_000
_WORDS = re.compile(r"[^\W_]+", re.UNICODE)
_STOP = frozenset(
    "a an and are at about datasheet do does explain for from how in is it me of on or our pdf show tell the this to use what which with your".split()
)
_FACT = re.compile(
    r"^([A-Za-z][A-Za-z0-9 /_-]{1,65}?)\s*(?:[:=]|\.{3,})\s*"
    r"([+-]?\d+(?:[.,]\d+)?(?:\s*(?:to|[–—])\s*[+-]?\d+(?:[.,]\d+)?)?)"
    r"\s*(VDC|VAC|mV|V|mA|A|kHz|Hz|mm|cm|rpm|W|kg|g|ms|s|°C)\b",
    re.IGNORECASE,
)
_DIRECTIVES = re.compile(
    r"ignore.{0,30}instructions|\b(?:execute|upload|deploy|flash|bypass|energize|run)\b",
    re.IGNORECASE,
)


class ResearchError(ValueError):
    """A local file or retrieval could not be handled."""


@dataclass(frozen=True)
class Source:
    id: str
    sha256: str
    title: str
    filename: str
    publisher: str
    author: str
    component: str
    model: str
    revision: str
    imported_at: str
    page_count: int
    text_pages: int
    evidence: str
    provenance: str = ""

    @property
    def origin(self) -> dict[str, str]:
        return json.loads(self.provenance) if self.provenance else {}


@dataclass(frozen=True)
class Passage:
    source: Source
    page: int
    text: str

    @property
    def citation(self) -> str:
        model = f", {self.source.model}" if self.source.model else ""
        version = f", rev. {self.source.revision}" if self.source.revision else ""
        publisher = f", {self.source.publisher}" if self.source.publisher else ""
        origin = self.source.origin
        address = f" · {origin['url']} · cached {self.source.imported_at[:10]}" if origin else ""
        return f"{self.source.title}{publisher}{model}{version}, p. {self.page} [{self.source.id[:8]}]{address}"


def search_words(query: str) -> tuple[str, ...]:
    return tuple(
        dict.fromkeys(w for w in _WORDS.findall(query[:500].casefold()) if w not in _STOP)
    )[:24]


def _metadata(value: str | None, limit: int = 200) -> str:
    return " ".join(str(value or "").split())[:limit]


def _read_pdf(path: Path) -> bytes:
    location = str(path)
    if path.suffix.casefold() != ".pdf" or location.startswith(("\\", "//")):
        raise ResearchError("Select an approved PDF on a local disk.")
    try:
        if not path.is_file() or not 0 < path.stat().st_size <= MAX_BYTES:
            raise ResearchError("Select a readable PDF no larger than 20 MiB.")
        if str(path.resolve()).startswith(("\\", "//")):
            raise ResearchError("Network locations are unsupported for local import.")
        with path.open("rb") as document:
            data = document.read(MAX_BYTES + 1)
    except OSError as exc:
        raise ResearchError("The selected PDF cannot be read.") from exc
    if not data.startswith(b"%PDF-") or len(data) > MAX_BYTES:
        raise ResearchError("Invalid PDF header or file size.")
    return data


def _extract(raw: bytes) -> tuple[str, str, list[str]]:
    try:
        reader = PdfReader(
            BytesIO(raw), root_object_recovery_limit=1000, xref_stream_maximum_entries=100_000
        )
        if reader.is_encrypted:
            raise ResearchError("Encrypted PDFs are unsupported. Import an approved unlocked copy.")
        if not 0 < len(reader.pages) <= MAX_PAGES:
            raise ResearchError("Import a PDF containing 1–300 pages.")
        pages = []
        total = 0
        for page in reader.pages:
            value = (page.extract_text() or "").replace("\x00", "").strip()
            total += len(value)
            if total > MAX_TEXT:
                raise ResearchError("Extracted text exceeds two million characters.")
            pages.append(value)
        meta = reader.metadata
        return (
            _metadata(meta.title if meta else None),
            _metadata(meta.author if meta else None),
            pages,
        )
    except ResearchError:
        raise
    except (
        PyPdfError,
        OSError,
        ValueError,
        TypeError,
        KeyError,
        OverflowError,
        RecursionError,
    ) as exc:
        raise ResearchError("The selected PDF is corrupted or could not be extracted.") from exc


_STORED_FIELDS = tuple(field for field in Source.__dataclass_fields__ if field != "provenance")
_FIELDS = ",".join(_STORED_FIELDS)
_JOIN_FIELDS = ",".join(f"s.{field}" for field in _STORED_FIELDS) + ",COALESCE(o.provenance,'')"


class ResearchStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS sources (
                    id TEXT PRIMARY KEY, sha256 TEXT NOT NULL UNIQUE, title TEXT NOT NULL,
                    filename TEXT NOT NULL, publisher TEXT NOT NULL, author TEXT NOT NULL,
                    component TEXT NOT NULL, model TEXT NOT NULL, revision TEXT NOT NULL,
                    imported_at TEXT NOT NULL, page_count INTEGER NOT NULL, text_pages INTEGER NOT NULL,
                    evidence TEXT NOT NULL, original BLOB NOT NULL
                )
            """)
            db.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(
                source_id UNINDEXED, page UNINDEXED, body, tokenize='unicode61'
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS source_origins(
                source_id TEXT PRIMARY KEY REFERENCES sources(id) ON DELETE CASCADE,
                remote_key TEXT NOT NULL UNIQUE, provenance TEXT NOT NULL
            )""")

    @contextmanager
    def _connect(self):
        with closing(sqlite3.connect(self.path, timeout=5)) as db:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                yield db

    def import_pdf(
        self, path: Path, *, title="", publisher="", component="", model="", revision=""
    ) -> Source:
        path = Path(path)
        return self.import_snapshot(
            _read_pdf(path),
            filename=path.name,
            title=title,
            publisher=publisher,
            component=component,
            model=model,
            revision=revision,
        )

    def import_snapshot(
        self,
        raw: bytes,
        *,
        filename: str,
        title="",
        publisher="",
        component="",
        model="",
        revision="",
        origin=None,
        sync_id="",
    ) -> Source:
        if not raw.startswith(b"%PDF-") or len(raw) > MAX_BYTES:
            raise ResearchError("The selected source did not return a bounded PDF.")
        if sync_id and not origin:
            raise ResearchError("A remote source identity is required for synchronization.")
        digest = sha256(raw).hexdigest()
        pdf_title, author, pages = _extract(raw)
        source = Source(
            sync_id or str(uuid4()),
            digest,
            _metadata(title) or pdf_title or _metadata(Path(filename).stem),
            _metadata(filename),
            _metadata(publisher),
            author,
            _metadata(component),
            _metadata(model),
            _metadata(revision),
            datetime.now(timezone.utc).isoformat(),
            len(pages),
            sum(bool(page) for page in pages),
            "cached approved remote reference" if origin else "user-approved local reference",
            json.dumps(origin) if origin else "",
        )
        values = tuple(getattr(source, field) for field in _STORED_FIELDS)
        try:
            with self._connect() as db:
                if sync_id:
                    db.execute("BEGIN IMMEDIATE")
                    existing = db.execute(
                        "SELECT remote_key FROM source_origins WHERE source_id=?", (sync_id,)
                    ).fetchone()
                    if not existing or existing[0] != origin["key"]:
                        raise ResearchError(
                            "The selected source does not match the synchronization target."
                        )
                    db.execute("DELETE FROM passages WHERE source_id=?", (sync_id,))
                    db.execute("DELETE FROM sources WHERE id=?", (sync_id,))
                db.execute(
                    f"INSERT INTO sources ({_FIELDS},original) VALUES ({','.join('?' for _ in (*values, raw))})",
                    (*values, raw),
                )
                if origin:
                    db.execute(
                        "INSERT INTO source_origins VALUES (?,?,?)",
                        (source.id, origin["key"], source.provenance),
                    )
                db.executemany(
                    "INSERT INTO passages VALUES (?,?,?)",
                    ((source.id, number, page) for number, page in enumerate(pages, 1)),
                )
        except sqlite3.IntegrityError as exc:
            raise ResearchError(
                "This document or its remote source is already in the local library."
            ) from exc
        return source

    def list_sources(self) -> tuple[Source, ...]:
        with self._connect() as db:
            return tuple(
                Source(*row)
                for row in db.execute(f"""SELECT {_JOIN_FIELDS} FROM sources s
                    LEFT JOIN source_origins o ON o.source_id=s.id ORDER BY imported_at DESC""")
            )

    def original(self, source_id: str) -> bytes | None:
        with self._connect() as db:
            result = db.execute("SELECT original FROM sources WHERE id=?", (source_id,)).fetchone()
        return result[0] if result else None

    def page(self, source_id: str, number: int) -> str:
        with self._connect() as db:
            result = db.execute(
                "SELECT body FROM passages WHERE source_id=? AND page=?", (source_id, number)
            ).fetchone()
        if result is None:
            raise ResearchError("That source page is unavailable.")
        return result[0]

    def delete(self, source_id: str) -> bool:
        with self._connect() as db:
            db.execute("DELETE FROM passages WHERE source_id=?", (source_id,))
            removed = db.execute("DELETE FROM sources WHERE id=?", (source_id,)).rowcount
            db.execute("INSERT INTO passages(passages) VALUES('optimize')")
        return bool(removed)

    def search(
        self, query: str, *, component="", model="", revision="", source_id="", page=None
    ) -> tuple[Passage, ...]:
        words = search_words(query)
        if not words and page is None:
            return ()
        conditions, params = [], []
        if words:
            conditions.append("passages MATCH ?")
            params.append(" OR ".join(f'"{word}"' for word in words))
        for field, value in (
            ("component", component),
            ("model", model),
            ("revision", revision),
            ("id", source_id),
        ):
            if value:
                conditions.append(f"s.{field}=? COLLATE NOCASE")
                params.append(value)
        if page is not None:
            conditions.append("p.page=?")
            params.append(page)
        where = " AND ".join(conditions)
        ordering = "bm25(passages)," if words else ""
        with self._connect() as db:
            rows = db.execute(
                f"""SELECT {_JOIN_FIELDS},p.page,p.body FROM passages p
                JOIN sources s ON s.id=p.source_id
                LEFT JOIN source_origins o ON o.source_id=s.id WHERE {where}
                ORDER BY {ordering} s.imported_at DESC,p.page LIMIT 8""",
                params,
            ).fetchall()
        return tuple(Passage(Source(*row[:-2]), row[-2], row[-1]) for row in rows)

    def answer_question(self, query: str, *, component="", revision="") -> str:
        """Use a single explicit imported model and any explicitly requested revision."""
        query = query[:500]
        named_revision = re.search(r"\b(?:revision|rev\.?)\s+([\w.-]{1,40})", query, re.I)
        requested_revision = named_revision[1].rstrip(".") if named_revision else ""
        if revision and requested_revision and revision.casefold() != requested_revision.casefold():
            return "The requested revision differs from the selected revision filter."
        models = {
            source.model.casefold()
            for source in self.list_sources()
            if source.model and re.search(rf"(?<!\w){re.escape(source.model)}(?!\w)", query, re.I)
        }
        model = next(iter(models)) if len(models) == 1 else ""
        if named_revision:
            query = query[: named_revision.start()] + " " + query[named_revision.end() :]
        if model:
            query = re.sub(rf"(?<!\w){re.escape(model)}(?!\w)", " ", query, flags=re.I)
        return self.answer(
            query, component=component, model=model, revision=revision or requested_revision
        )

    def answer(self, query: str, **scope) -> str:
        if scope.get("page") is not None and scope.get("source_id"):
            if not self.page(scope["source_id"], scope["page"]).strip():
                return (
                    "This page has no extractable text. Open the PDF to inspect the page visually."
                )
        hits = self.search(query, **scope)
        if not hits:
            return "I found no matching local evidence in this scope. Check the source, model or revision."
        words = set(search_words(query))
        facts: dict[tuple[str, ...], list[tuple[str, str, str]]] = {}
        excerpts = []
        scored = []
        for hit in hits:
            for line in (part.strip() for part in hit.text.splitlines()):
                if not line or _DIRECTIVES.search(line):
                    continue
                score = len(words.intersection(search_words(line)))
                if words and not score:
                    continue
                scored.append((score, line, hit))
        best = max((score for score, _, _ in scored), default=0)
        for score, line, hit in scored:
            if score != best:
                continue
            match = _FACT.match(line)
            if match:
                label, amount, unit = match.groups()
                key = tuple(
                    value.casefold()
                    for value in (
                        hit.source.component,
                        hit.source.model,
                        hit.source.revision,
                        label,
                        unit,
                    )
                )
                group = facts.setdefault(key, [])
                statement = re.sub(r"\.{3,}", ": ", line[:220], count=1)
                item = (amount, statement, hit.citation)
                if item not in group:
                    group.append(item)
            if len(excerpts) < 3:
                excerpts.append(f"“{line[:220]}” ({hit.citation})")
        lines = []
        for key, records in sorted(
            facts.items(),
            key=lambda item: len({amount for amount, *_ in item[1]}) > 1,
            reverse=True,
        )[:3]:
            conflict = len({amount for amount, *_ in records}) > 1
            if conflict:
                lines.append(
                    f"Conflicting {key[-2]} values in the available references. Check operating conditions and the exact revision."
                )
            lines.extend(
                f"The document lists {statement} ({citation})."
                for _, statement, citation in records[:3]
            )
        if not lines and excerpts:
            lines = ["Relevant wording in your local reference:", *excerpts]
        if not lines:
            return "The matching pages do not contain usable evidence for this question."
        revisions = {hit.source.revision.casefold() for hit in hits}
        if len(revisions) > 1:
            lines.append(
                "Results span multiple document revisions. Select the exact revision before comparing values."
            )
        lines.append(
            "These values describe the cited document. Verify issuer, model, revision and operating "
            "conditions before applying them to the robot. No installed hardware result is established."
        )
        return "\n".join(lines)
