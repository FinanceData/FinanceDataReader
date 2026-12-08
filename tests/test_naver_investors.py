from urllib.parse import parse_qs, urlparse

import pandas as pd
import pytest

import FinanceDataReader as fdr
from FinanceDataReader.naver import snap


def trend_item(date, close, change, rate, volume, organization, foreign, holding, ratio):
    # Shape of stock.naver.com /api/stockSecurity/investor-trend/v2/domestic/{code} items (values are strings)
    return {
        "localTradedAt": date,
        "foreignHoldingStockQuantity": str(holding),
        "foreignHoldingRatio": str(ratio),
        "krx": {
            "foreignNetVolume": str(foreign),
            "organizationNetVolume": str(organization),
            "individualNetVolume": "0",
            "closingPrice": str(close + 600),  # after-hours price, must not be used
            "regularMarketClosingPrice": str(close),
            "regularMarketChangePrice": str(change),
            "regularMarketChangeRate": str(rate),
            "tradingVolume": str(volume),
        },
        "nxt": None,
    }


ITEMS = [
    trend_item("2026-12-07", 185500, -3300, -1.75, 15903784, -219065, -709841, 2689370741, 46.00),
    trend_item("2026-12-04", 188800, -12200, -6.07, 26210588, 1871819, -1445033, 2690288004, 46.02),
    trend_item("2026-12-03", 201000, 5500, 2.81, 14065306, 1366556, 1468553, 2692767925, 46.06),
]


def mock_api(monkeypatch, pages):
    """pages: list of (items, cursor) returned in order; records each request's query"""
    requests_made = []

    def get(url, params=None, headers=None, **kwargs):
        requests_made.append((url, dict(params or {})))
        items, cursor = pages[len(requests_made) - 1]

        class Response:
            def raise_for_status(self):
                pass

            def json(self):
                return {"hasNext": cursor is not None, "items": items, "cursor": cursor}

        return Response()

    monkeypatch.setattr(snap.requests, "get", get)
    return requests_made


def test_investors_columns_values_and_order(monkeypatch):
    requests_made = mock_api(monkeypatch, [(ITEMS, "MjAyNjEyMDI")])

    df = snap.investors("005930", count=3)

    assert list(df.columns) == ["종가", "전일비", "등락률", "거래량", "기관순매매량",
                                "외국인순매매량", "외국인보유주수", "외국인보유율"]
    assert df.index.name == "날짜"
    assert list(df.index) == list(pd.to_datetime(["2026-12-03", "2026-12-04", "2026-12-07"]))
    last = df.loc["2026-12-07"]
    assert last["종가"] == 185500  # regular-market close, not the after-hours closingPrice
    assert last["전일비"] == -3300
    assert last["등락률"] == pytest.approx(-1.75)
    assert last["거래량"] == 15903784
    assert last["기관순매매량"] == -219065
    assert last["외국인순매매량"] == -709841
    assert last["외국인보유주수"] == 2689370741
    assert last["외국인보유율"] == pytest.approx(46.00)

    url, params = requests_made[0]
    assert url.endswith("/api/stockSecurity/investor-trend/v2/domestic/005930")
    assert params == {"exchangeType": "krx", "size": 3}


def test_investors_follows_cursor_until_count(monkeypatch):
    requests_made = mock_api(monkeypatch, [(ITEMS[:2], "MjAyNjEyMDQ"), (ITEMS[2:], "MjAyNjEyMDI")])

    df = snap.investors("005930", count=3)

    assert len(df) == 3
    assert [p for _, p in requests_made] == [
        {"exchangeType": "krx", "size": 3},
        {"exchangeType": "krx", "size": 1, "cursor": "MjAyNjEyMDQ"},
    ]


def test_investors_stops_when_no_more_data(monkeypatch):
    requests_made = mock_api(monkeypatch, [(ITEMS, None)])

    df = snap.investors("005930", count=20)

    assert len(df) == 3
    assert len(requests_made) == 1


def test_investors_invalid_code_raises(monkeypatch):
    mock_api(monkeypatch, [([], None)])

    with pytest.raises(Exception, match="999999"):
        snap.investors("999999")


def test_snap_data_reader_routes_to_investors(monkeypatch):
    mock_api(monkeypatch, [(ITEMS, None)])

    df = fdr.SnapDataReader("NAVER/INVESTORS/005930")

    assert len(df) == 3
    assert df["종가"].iloc[-1] == 185500
