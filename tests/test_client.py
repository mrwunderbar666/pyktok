from itertools import islice
from unittest import mock

import pytest

from pyktok.client import UnofficialApiClient


class FakeResponse:
    def __init__(self, data):
        self.data = data

    def json(self):
        return self.data


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr("browser_cookie3.firefox", lambda domain_name: {})
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    return UnofficialApiClient("firefox")


def fake_get(client, pages):
    """Replace the session's get with one that returns pages by (url, cursor)."""
    calls = []

    def get(url, params=None, cookies=None):
        calls.append((url, params))
        return FakeResponse(pages[(url, params.get("cursor"))])

    client._session.get = get
    return calls


def test_get_comments_follows_cursor(client):
    url = "https://www.tiktok.com/api/comment/list/"
    pages = {
        (url, 0): {
            "status_code": 0,
            "comments": [{"cid": "c1"}, {"cid": "c2"}],
            "has_more": 1,
            "cursor": 20,
        },
        (url, 20): {"status_code": 0, "comments": [{"cid": "c3"}], "has_more": 0},
    }
    calls = fake_get(client, pages)
    assert [c["cid"] for c in client.get_comments("123")] == ["c1", "c2", "c3"]
    assert [c[1]["cursor"] for c in calls] == [0, 20]
    assert calls[0][1]["aweme_id"] == "123"
    assert calls[0][1]["aid"] == 1988


def test_get_comments_stops_early_with_islice(client):
    url = "https://www.tiktok.com/api/comment/list/"
    pages = {
        (url, 0): {
            "status_code": 0,
            "comments": [{"cid": "c1"}, {"cid": "c2"}],
            "has_more": 1,
            "cursor": 20,
        },
    }
    calls = fake_get(client, pages)
    comments = islice(client.get_comments("123", replies=False), 2)
    assert [c["cid"] for c in comments] == ["c1", "c2"]
    assert len(calls) == 1  # the second page is never requested


def test_bad_status_yields_nothing(client):
    url = "https://www.tiktok.com/api/comment/list/"
    fake_get(client, {(url, 0): {"status_code": 10201}})
    assert list(client.get_comments("123")) == []


def test_get_comments_with_replies(client):
    url = "https://www.tiktok.com/api/comment/list/"
    reply_url = "https://www.tiktok.com/api/comment/list/reply/"
    pages = {
        (url, 0): {
            "status_code": 0,
            "comments": [{"cid": "c1", "reply_comment_total": 1}, {"cid": "c2"}],
            "has_more": 0,
        },
        (reply_url, 0): {"status_code": 0, "comments": [{"cid": "r1"}], "has_more": 0},
    }
    fake_get(client, pages)
    assert [c["cid"] for c in client.get_comments("123")] == ["c1", "r1", "c2"]


def test_reads_firefox_cookies():
    with mock.patch("browser_cookie3.firefox") as firefox:
        UnofficialApiClient("firefox")
        firefox.assert_called_once_with(domain_name="tiktok.com")
