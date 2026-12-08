import pandas as pd

from FinanceDataReader.naver import snap


def minute_item(time, price, change, movement, ask, bid, volume, executed, value):
    # Shape of stock.naver.com /api/stockSecurity/items/v2/domestic/{code}/intraday-prices/paged items (values are strings)
    return {
        "localTradedAt": f"2026-12-07T{time}:00+09:00",
        "currentPrice": str(price),
        "executedVolume": None if executed is None else str(executed),
        "changePrice": str(change),
        "priceMovement": movement,
        "askPrice": str(ask),
        "bidPrice": str(bid),
        "tradingVolume": str(volume),
        "tradingValue": str(value),
    }


# The API returns newest first, 100 rows per page at most
PAGE1 = [
    minute_item("15:30", 186000, 2800, "falling", 186100, 186000, 15000000, 900000, 2800000),
    minute_item("09:01", 192500, 0, "unchanged", 192500, 192400, 548643, 101706, 105870),
]
PAGE2 = [
    minute_item("09:00", 192700, 3900, "rising", 192700, 192600, 446937, None, 86297),
]


def mock_api(monkeypatch, pages, base="2026-12-07T19:59:00+09:00"):
    """pages: list of item lists returned in order; records each request's url and query"""
    requests_made = []

    def get(url, params=None, headers=None, **kwargs):
        requests_made.append((url, dict(params or {})))
        n = len(requests_made) - 1

        class Response:
            def raise_for_status(self):
                pass

            def json(self):
                return {
                    "totalCount": str(sum(map(len, pages))),
                    "items": pages[n],
                    "size": "100",
                    "index": str(n),
                    "baseTradedAt": base if pages[n] else None,
                    "hasNext": n + 1 < len(pages),
                }

        return Response()

    monkeypatch.setattr(snap.requests, "get", get)
    return requests_made


def test_minute_columns_values_and_order(monkeypatch):
    mock_api(monkeypatch, [PAGE1, PAGE2])

    df = snap.stock_price_minute("005930", "2026-12-07")

    assert df.index.name == "체결시각"
    assert list(df.columns) == ["체결가", "전일비", "매도", "매수", "거래량", "변동량", "거래대금"]
    assert list(df.index) == [pd.Timestamp("2026-12-07 09:00"), pd.Timestamp("2026-12-07 09:01"), pd.Timestamp("2026-12-07 15:30")]
    assert df.index.tz is None

    last = df.loc["2026-12-07 15:30"]
    assert last["체결가"] == 186000
    assert last["전일비"] == -2800  # falling -> negative
    assert last["매도"] == 186100 and last["매수"] == 186000
    assert last["거래량"] == 15000000 and last["변동량"] == 900000 and last["거래대금"] == 2800000

    assert df.loc["2026-12-07 09:00", "전일비"] == 3900
    assert df.loc["2026-12-07 09:01", "전일비"] == 0
    assert pd.isna(df.loc["2026-12-07 09:00", "변동량"])
    assert all(str(t) == "Int64" for t in df.dtypes)


def test_minute_pages_with_the_same_base_time(monkeypatch):
    requests_made = mock_api(monkeypatch, [PAGE1, PAGE2])

    snap.stock_price_minute("005930", "20261207")

    assert len(requests_made) == 2
    url, first = requests_made[0]
    assert url == "https://stock.naver.com/api/stockSecurity/items/v2/domestic/005930/intraday-prices/paged"
    assert first == {"tradedDate": "2026-12-07", "size": 100, "index": 0}
    assert requests_made[1][1] == {"tradedDate": "2026-12-07", "size": 100, "index": 1, "baseTradedAt": "2026-12-07T19:59:00+09:00"}


def test_minute_defaults_to_today(monkeypatch):
    requests_made = mock_api(monkeypatch, [PAGE1])

    snap.stock_price_minute("005930")

    assert requests_made[0][1]["tradedDate"] == pd.Timestamp.today().strftime("%Y-%m-%d")


def test_minute_no_data_returns_empty_frame(monkeypatch):
    mock_api(monkeypatch, [[]])

    df = snap.stock_price_minute("005930", "2026-11-02")

    assert df.empty
    assert df.index.name == "체결시각"
    assert list(df.columns) == ["체결가", "전일비", "매도", "매수", "거래량", "변동량", "거래대금"]
