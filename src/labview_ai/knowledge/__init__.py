"""Metadata-only RAG interfaces. No fetch, document extraction, or file execution."""
import re
from dataclasses import dataclass
from datetime import date
from typing import Protocol


@dataclass(frozen=True, slots=True)
class SourceMetadata:
    source_url: str
    license: str
    version: str
    extracted_at: str
    sha256: str
    target: str
    verification: str

    def __post_init__(self):
        for value in (self.source_url, self.license, self.version, self.extracted_at,
                      self.sha256, self.target, self.verification):
            if not isinstance(value, str) or not value.strip() or len(value) > 2048:
                raise ValueError('Metadata fields must be nonempty strings up to 2048 characters.')
        if not re.fullmatch('[a-f0-9]{64}', self.sha256):
            raise ValueError('Supply the SHA-256 of the source; contents are not ingested.')
        date.fromisoformat(self.extracted_at)
        if self.target not in ('host', 'myrio_rt'):
            raise ValueError('Unknown metadata target.')
        if self.verification not in ('discovered', 'parsed', 'reviewed',
                                     'labview-verified', 'hardware-verified'):
            raise ValueError('Unknown verification status.')

    @property
    def authorizes_execution(self) -> bool:
        """Even asserted verification metadata cannot authorize a builder operation."""
        return False


class IngestionPort(Protocol):
    def ingest(self, record: SourceMetadata) -> None: ...


class RetrievalPort(Protocol):
    def search(self, query: str, *, limit: int = 10) -> tuple[SourceMetadata, ...]: ...


class MetadataIndex:
    """Bounded in-memory reference index; metadata remains untrusted reference data."""

    def __init__(self):
        self._records: dict[SourceMetadata, None] = {}

    def ingest(self, record: SourceMetadata) -> None:
        if not isinstance(record, SourceMetadata):
            raise TypeError('Only SourceMetadata records may be ingested.')
        if len(self._records) >= 10000 and record not in self._records:
            raise ValueError('Metadata index capacity reached.')
        self._records[record] = None

    def search(self, query: str, *, limit: int = 10) -> tuple[SourceMetadata, ...]:
        if not isinstance(query, str) or len(query) > 4096:
            raise ValueError('Query must be text up to 4096 characters.')
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError('Limit must be between 1 and 100.')
        return tuple(record for record in self._records
                     if query.casefold() in ' '.join((record.source_url, record.version,
                                                     record.target)).casefold())[:limit]
