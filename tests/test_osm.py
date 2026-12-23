from __future__ import annotations

import io
import json
from urllib.request import Request

import pytest

from earthdetail import osm


def test_build_query_uses_bbox_and_expected_osm_feature_families():
    query = osm.build_query((-6.32, 40.28, -6.28, 40.32))
    assert "[out:json][timeout:25]" in query
    assert "nwr[building](40.28,-6.32,40.32,-6.28)" in query
    assert "way[highway]" in query
    assert "nwr[waterway]" in query


def test_build_query_rejects_large_or_invalid_bbox():
    with pytest.raises(ValueError):
        osm.build_query((-10, 30, 10, 40))
    with pytest.raises(ValueError):
        osm.build_query((5, 40, 4, 41))


def test_discover_osm_summarises_without_writing(monkeypatch):
    payload = {
        "osm3s": {"timestamp_osm_base": "2026-12-20T00:00:00Z"},
        "elements": [
            {"type": "way", "tags": {"building": "yes"}},
            {"type": "way", "tags": {"highway": "residential"}},
            {"type": "way", "tags": {"highway": "path"}},
            {"type": "relation", "tags": {"natural": "water"}},
            {"type": "node", "tags": {}},
        ],
    }

    def fake_urlopen(request, timeout):
        assert isinstance(request, Request)
        assert request.full_url == osm.DEFAULT_ENDPOINT
        assert request.get_header("User-agent").startswith("EarthDetail/")
        assert timeout == 20
        return io.BytesIO(json.dumps(payload).encode())

    monkeypatch.setattr(osm.urllib.request, "urlopen", fake_urlopen)
    result = osm.discover_osm((-6.32, 40.28, -6.28, 40.32), timeout=20)
    assert result.element_count == 5
    assert result.node_count == 1
    assert result.way_count == 3
    assert result.relation_count == 1
    assert result.buildings == 1
    assert result.roads == 1
    assert result.paths == 1
    assert result.water_features == 1


def test_discover_osm_rejects_non_https_endpoint():
    with pytest.raises(ValueError):
        osm.discover_osm((-6.32, 40.28, -6.28, 40.32), endpoint="http://example.test/api")
