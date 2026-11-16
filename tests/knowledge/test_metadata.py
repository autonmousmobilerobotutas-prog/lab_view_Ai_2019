import pytest

from labview_ai.knowledge import MetadataIndex, SourceMetadata


def record(**kwargs):
    values = dict(source_url='https://example.org/reference', license='metadata-only',
                  version='2019', extracted_at='2026-11-16', sha256='a' * 64,
                  target='host', verification='discovered')
    return SourceMetadata(**(values | kwargs))


def test_metadata_only_and_deduplication():
    index = MetadataIndex()
    item = record()
    index.ingest(item)
    index.ingest(item)
    assert index.search('2019') == (item,)
    assert index.search('absent') == ()
    assert not item.authorizes_execution


@pytest.mark.parametrize('kwargs', [dict(sha256='bad'), dict(target='moon'),
                                     dict(verification='approved'), dict(license=''),
                                     dict(extracted_at='yesterday')])
def test_invalid_metadata(kwargs):
    with pytest.raises(ValueError):
        record(**kwargs)


def test_no_document_body_field():
    with pytest.raises(TypeError):
        record(contents='private manual')


def test_verified_metadata_does_not_grant_execution():
    assert not record(verification='labview-verified').authorizes_execution
