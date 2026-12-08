import pandas as pd
import pytest

from FinanceDataReader.naver import snap

COLUMNS = ['N', '종목코드', '종목명', '현재가', '전일비', '등락률', '액면가',
    '거래량', '시가', '고가', '저가', '매수호가', '매도호가', '매수총잔량', '매도총잔량',
    '거래대금', '전일거래량', '외국인비율', '상장주식수', '시가총액', '자산총계', '부채총계',
    '매출액', '매출액증가율', '영업이익', '영업이익증가율', '당기순이익', '주당순이익', '보통주배당금',
    'PER', 'ROE', 'ROA', 'PBR', '유보율']


def ranking_item(code, name, market, cap, price=185800, change=-600):
    # Shape of stock.naver.com /api/domestic/market/stock/ranking items (values are strings, money in won)
    return {
        "itemCode": code, "itemName": name, "marketType": market, "stockEndType": "stock",
        "listedStockCount": "5846278608", "prevTradingVolume": "15903784", "foreignHoldRatio": "46.0",
        "per": "5.84", "eps": "31809", "pbr": "2.0", "roe": "10.85", "roa": "8.36",
        "dividendAmount": "5913.00000", "sales": "333605900000000", "salesIncreaseRate": "10.88",
        "operatingProfit": "43601100000000", "operatingProfitIncreaseRate": "33.23",
        "netIncome": "45206800000000", "totalAssets": "566942100000000",
        "totalLiabilities": "130621800000000", "reserveRatio": "45296.17",
        "krx": {
            "currentPrice": str(price), "changePrice": str(change), "changeRate": "-0.32",
            "openingPrice": "180500", "highPrice": "186500", "lowPrice": "180300",
            "tradingVolume": "8817437", "tradingValue": "1621219000000", "marketCap": str(cap),
            "askPrice": "185900", "bidPrice": "185800", "askVolume": "77203", "bidVolume": "52033",
        },
        "nxt": {"currentPrice": "999999", "marketCap": "1"},  # NXT values must not be used
    }


SAMSUNG = ranking_item("005930", "삼성전자", "KOSPI", 1086238565000000)
HYNIX = ranking_item("000660", "SK하이닉스", "KOSPI", 886326062000000, price=1253000, change=19000)
ALTEOGEN = ranking_item("196170", "알테오젠", "KOSDAQ", 12666021000000, price=181800, change=1200)


def mock_api(monkeypatch, pages):
    """pages: list of item lists returned in order; records each request"""
    requests_made = []

    def get(url, params=None, headers=None, **kwargs):
        requests_made.append((url, dict(params or {})))
        n = len(requests_made) - 1

        class Response:
            def raise_for_status(self):
                pass

            def json(self):
                return {"hasNext": n + 1 < len(pages), "totalCount": str(sum(map(len, pages))),
                        "size": "100", "index": str(n), "items": pages[n]}

        return Response()

    monkeypatch.setattr(snap.requests, "get", get)
    return requests_made


def test_marcap_columns_units_and_order(monkeypatch):
    mock_api(monkeypatch, [[SAMSUNG, ALTEOGEN], [HYNIX]])

    df = snap.marcap(verbose=0)

    assert list(df.columns) == COLUMNS
    assert df['종목코드'].tolist() == ['005930', '000660', '196170']  # sorted by 시가총액
    assert df['N'].tolist() == [1, 2, 3]
    assert list(df.index) == [0, 1, 2]

    row = df.iloc[0]
    assert row['현재가'] == 185800
    assert row['전일비'] == -600
    assert row['등락률'] == pytest.approx(-0.0032)
    assert pd.isna(row['액면가'])
    assert row['매수호가'] == 185800 and row['매도호가'] == 185900
    assert row['매수총잔량'] == 52033 and row['매도총잔량'] == 77203
    assert row['거래대금'] == pytest.approx(1621219.0)  # 백만원
    assert row['상장주식수'] == pytest.approx(5846278.608)  # 천주
    assert row['시가총액'] == pytest.approx(10862385.65)  # 억원
    assert row['자산총계'] == pytest.approx(5669421.0)
    assert row['부채총계'] == pytest.approx(1306218.0)
    assert row['매출액'] == pytest.approx(3336059.0)
    assert row['영업이익'] == pytest.approx(436011.0)
    assert row['당기순이익'] == pytest.approx(452068.0)
    assert row['매출액증가율'] == pytest.approx(10.88)
    assert row['영업이익증가율'] == pytest.approx(33.23)
    assert row['외국인비율'] == pytest.approx(46.0)
    assert row['전일거래량'] == 15903784
    assert row['주당순이익'] == 31809 and row['보통주배당금'] == 5913
    assert row['PER'] == pytest.approx(5.84) and row['PBR'] == pytest.approx(2.0)
    assert row['ROE'] == pytest.approx(0.1085) and row['ROA'] == pytest.approx(0.0836)
    assert row['유보율'] == pytest.approx(452.9617)


@pytest.mark.parametrize("market, expected", [
    ("KRX", None),
    ("kospi", "KOSPI"),
    (" KOSDAQ ", "KOSDAQ"),
])
def test_marcap_requests_market_cap_ranking(monkeypatch, market, expected):
    requests_made = mock_api(monkeypatch, [[SAMSUNG], [HYNIX]])

    snap.marcap(market, verbose=0)

    url, first = requests_made[0]
    assert url == "https://stock.naver.com/api/domestic/market/stock/ranking"
    assert first.get("marketType") == expected
    assert first["listingType"] == "marketCapDesc" and first["exchangeType"] == "krx" and first["size"] == 100
    assert [params["index"] for _, params in requests_made] == [0, 1]


def test_marcap_rejects_unknown_market():
    with pytest.raises(ValueError):
        snap.marcap("NASDAQ")


def test_marcap_verbose_shows_progress(monkeypatch, capsys):
    mock_api(monkeypatch, [[SAMSUNG]])

    snap.marcap(verbose=1)

    assert "1/1" in capsys.readouterr().err
