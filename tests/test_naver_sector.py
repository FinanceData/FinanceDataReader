from urllib.parse import urlparse

from FinanceDataReader.naver import snap

INDUSTRIES = "/api/stockSecurity/rankings/v2/domestic/industries"


def sector(code, name):
    # Shape of stock.naver.com /api/stockSecurity/rankings/v2/domestic/industries items (trimmed)
    return {"ranking": "1", "code": code, "name": name, "changeRate": "1.0", "risingCount": "1"}


def stock(code, name, market, kind="stock"):
    # Shape of stock.naver.com /api/domestic/market/upjong/{no}/stocklist items (trimmed)
    return {"itemCode": code, "itemName": name, "marketType": market, "stockEndType": kind, "krx": {}, "nxt": None}


def mock_api(monkeypatch, responses):
    """responses: {path: [(items, cursor), ...]} served in order per path; records each request"""
    requests_made = []
    served = {}

    def get(url, params=None, headers=None, **kwargs):
        path = urlparse(url).path
        requests_made.append((url, dict(params or {})))
        n = served.get(path, 0)
        served[path] = n + 1
        items, cursor = responses[path][n]

        class Response:
            def raise_for_status(self):
                pass

            def json(self):
                return {"hasNext": cursor is not None, "cursor": cursor, "items": items}

        return Response()

    monkeypatch.setattr(snap.requests, "get", get)
    return requests_made


def test_sector_stock_list_columns_and_rows(monkeypatch):
    mock_api(monkeypatch, {
        INDUSTRIES: [([sector("278", "반도체와반도체장비"), sector("25", "기타")], None)],
        "/api/domestic/market/upjong/278/stocklist": [
            ([stock("005930", "삼성전자", "KOSPI"), stock("240810", "원익IPS", "KOSDAQ")], "MjQwODEw"),
            ([stock("0061P0", "예시코넥스", "KONEX", "konex")], None),
        ],
        "/api/domestic/market/upjong/25/stocklist": [([stock("069500", "KODEX 200", "KOSPI", "etf")], None)],
    })

    df = snap.sector_stock_list()

    assert list(df.columns) == ["종목코드", "종목명", "시장", "업종명", "업종코드", "종류"]
    assert df.values.tolist() == [
        ["005930", "삼성전자", "KOSPI", "반도체와반도체장비", "278", "stock"],
        ["240810", "원익IPS", "KOSDAQ", "반도체와반도체장비", "278", "stock"],
        ["0061P0", "예시코넥스", "KONEX", "반도체와반도체장비", "278", "konex"],
        ["069500", "KODEX 200", "KOSPI", "기타", "25", "etf"],
    ]


def test_sector_stock_list_follows_cursor_with_max_page_size(monkeypatch):
    requests_made = mock_api(monkeypatch, {
        INDUSTRIES: [([sector("278", "반도체와반도체장비")], "Mjc4LDEuMA"), ([sector("305", "전기유틸리티")], None)],
        "/api/domestic/market/upjong/278/stocklist": [([stock("005930", "삼성전자", "KOSPI")], "MDA1OTMw"), ([], None)],
        "/api/domestic/market/upjong/305/stocklist": [([stock("015760", "한국전력", "KOSPI")], None)],
    })

    df = snap.sector_stock_list()

    assert df["업종코드"].tolist() == ["278", "305"]
    assert all(params["size"] == 100 for _, params in requests_made)
    assert requests_made[0] == ("https://stock.naver.com" + INDUSTRIES, {"size": 100})
    assert requests_made[1] == ("https://stock.naver.com" + INDUSTRIES, {"size": 100, "cursor": "Mjc4LDEuMA"})
    assert requests_made[3][1] == {"size": 100, "cursor": "MDA1OTMw"}


def test_sector_stock_list_verbose_prints_each_sector(monkeypatch, capsys):
    mock_api(monkeypatch, {
        INDUSTRIES: [([sector("305", "전기유틸리티")], None)],
        "/api/domestic/market/upjong/305/stocklist": [([stock("015760", "한국전력", "KOSPI")], None)],
    })

    snap.sector_stock_list(verbose=True)

    assert "전기유틸리티(1종목) https://stock.naver.com/market/stock/kr/industry/305" in capsys.readouterr().out
