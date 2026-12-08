# navercomp.wisereport.co.kr closes connections that have no browser User-Agent (#294).
# These offline tests check that every wisereport request sends one.

import pytest

from FinanceDataReader.naver import snap


class StopRequest(Exception):
    pass


@pytest.fixture
def captured(monkeypatch):
    calls = []

    def get(url, *args, headers=None, **kwargs):
        calls.append((url, headers or {}))
        raise StopRequest(url)

    monkeypatch.setattr(snap.requests, "get", get)
    return calls


@pytest.mark.parametrize("call", [
    lambda: snap.finstate_summary("005930"),
    lambda: snap.finstate_detail("005930"),
    lambda: snap.invest_index("005930"),
    lambda: snap.free_float_rate("005930"),
], ids=["finstate_summary", "finstate_detail", "invest_index", "free_float_rate"])
def test_wisereport_requests_send_browser_user_agent(captured, call):
    with pytest.raises(StopRequest):
        call()

    url, headers = captured[0]
    assert "wisereport.co.kr" in url or "companyinfo.stock.naver.com" in url
    assert headers.get("User-Agent", "").startswith("Mozilla/5.0")


def test_data_requests_keep_referer(monkeypatch):
    calls = []
    encparam_page = "<script> encparam: 'abc123' </script>"

    def get(url, *args, headers=None, **kwargs):
        calls.append((url, headers or {}))
        if len(calls) == 1:
            class Page:
                text = encparam_page
            return Page()
        raise StopRequest(url)

    monkeypatch.setattr(snap.requests, "get", get)

    with pytest.raises(StopRequest):
        snap.finstate_summary("005930")

    data_url, headers = calls[1]
    assert "encparam=abc123" in data_url
    assert headers["Referer"] == data_url
    assert headers["User-Agent"].startswith("Mozilla/5.0")
