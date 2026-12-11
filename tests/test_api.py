"""Tests for src/api.py that never touch the network: get_json is replaced by a fake."""

from src import api


def test_solar_cache_path_makes_a_safe_file_name():
    assert api.solar_cache_path("Mojave Desert, CA").name == "solar_mojave_desert_ca.json"


def test_site_list_matches_the_sites_dict():
    sites = api.site_list()
    assert len(sites) == len(api.SITES)
    first = sites[0]
    assert (first.lat, first.lon, first.category) == api.SITES[first.name]


def test_launch_pages_follow_next_and_send_params_only_once(monkeypatch):
    pages = {
        "page-1": {"count": 3, "next": "page-2", "results": ["a", "b"]},
        "page-2": {"count": 3, "next": None, "results": ["c"]},
    }
    calls = []

    def fake_get_json(url, params=None):
        calls.append((url, params))
        return pages[url], 200

    monkeypatch.setattr(api, "get_json", fake_get_json)
    monkeypatch.setattr(api, "PAUSE_SECONDS", 0)

    results, status = api.get_launch_pages("page-1", {"limit": 2})
    assert results == ["a", "b", "c"]
    assert status == 200
    assert calls == [("page-1", {"limit": 2}), ("page-2", None)]     # params only on page 1


def test_launch_pages_return_none_when_a_request_fails(monkeypatch):
    def failing_get_json(url, params=None):
        return None, 429                                              # rate limited

    monkeypatch.setattr(api, "get_json", failing_get_json)
    monkeypatch.setattr(api, "PAUSE_SECONDS", 0)

    results, status = api.get_launch_pages("page-1", {"limit": 2})
    assert results is None
    assert status == 429


def test_coordinate_error_checks_both_ranges():
    assert api.coordinate_error(35.0, -116.5) is None
    assert api.coordinate_error(-90, 180) is None                     # the edges are valid
    assert "Latitude" in api.coordinate_error(95.0, 0.0)
    assert "Longitude" in api.coordinate_error(0.0, -200.0)
