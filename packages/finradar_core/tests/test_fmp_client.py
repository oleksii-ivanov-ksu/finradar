import logging

import pytest
import requests

from finradar_core.data.fmp_client import (
    FMPClient,
    FMPEmptyResponseError,
    FMPForbiddenError,
    FMPRateLimitedError,
)


class FakeResponse:
    def __init__(self, status: int, payload):
        self.status_code = status
        self._payload = payload
        self.text = str(payload)

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []

    def get(self, url, params=None, timeout=None, headers=None):
        self.calls.append({"url": url, "params": params, "timeout": timeout})
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class NoLimit:
    def acquire(self):
        pass


def make_client(responses):
    session = FakeSession(responses)
    return FMPClient("secret-key", rate_limiter=NoLimit(), session=session), session


def test_key_is_sent_as_param_and_timeout_is_set():
    client, session = make_client([FakeResponse(200, [{"symbol": "AOS"}])])
    assert client.profile("AOS") == {"symbol": "AOS"}
    call = session.calls[0]
    assert call["params"]["apikey"] == "secret-key"
    assert call["timeout"] is not None
    assert "apikey" not in call["url"]


def test_retries_on_5xx_then_succeeds(monkeypatch):
    monkeypatch.setattr(
        "finradar_core.data.fmp_client.FMPClient._get_with_retry.retry.wait", lambda *_: 0
    )
    client, session = make_client(
        [FakeResponse(503, None), requests.ConnectionError(), FakeResponse(200, [1, 2])]
    )
    assert client.get("/x") == [1, 2]
    assert len(session.calls) == 3


def test_rate_limit_after_retries_raises_without_key_in_message(monkeypatch, caplog):
    monkeypatch.setattr(
        "finradar_core.data.fmp_client.FMPClient._get_with_retry.retry.wait", lambda *_: 0
    )
    client, _ = make_client([FakeResponse(429, None)] * 4)
    with caplog.at_level(logging.WARNING), pytest.raises(FMPRateLimitedError) as exc:
        client.get("/income-statement", {"symbol": "AOS"})
    assert "secret-key" not in str(exc.value)
    assert "secret-key" not in caplog.text


def test_errors_are_picklable_for_celery():
    import pickle

    error = FMPRateLimitedError("rate limited", "/x", 429)
    restored = pickle.loads(pickle.dumps(error))
    assert (
        isinstance(restored, FMPRateLimitedError)
        and restored.endpoint == "/x"
        and restored.status == 429
    )
    assert str(restored) == "rate limited [/x]"


def test_forbidden_and_empty_are_distinct():
    client, _ = make_client([FakeResponse(403, {"Error Message": "plan"})])
    with pytest.raises(FMPForbiddenError):
        client.get("/x")
    client, _ = make_client([FakeResponse(200, [])])
    with pytest.raises(FMPEmptyResponseError):
        client.get("/x")


def test_sec_filings_paginates_and_filters_form_types():
    page1 = [{"formType": "10-K", "id": i} for i in range(1000)]
    page2 = [{"formType": "8-K", "id": 1}, {"formType": "10-Q", "id": 2}]
    client, session = make_client([FakeResponse(200, page1), FakeResponse(200, page2)])
    filings = client.sec_filings("AOS")
    assert len(filings) == 1001
    assert session.calls[1]["params"]["page"] == 1
    assert session.calls[0]["params"]["from"] == "2000-01-01" and "to" in session.calls[0]["params"]


def test_price_history_is_sorted_oldest_first():
    client, _ = make_client(
        [
            FakeResponse(
                200, [{"date": "2024-01-03", "close": 2}, {"date": "2024-01-02", "close": 1}]
            )
        ]
    )
    rows = client.price_history("AOS", "2024-01-01", "2024-01-31")
    assert [r["date"] for r in rows] == ["2024-01-02", "2024-01-03"]
