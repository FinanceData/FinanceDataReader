import pytest

from FinanceDataReader.naver import snap

from test_naver_marcap import COLUMNS, mock_api, ranking_item

UP_COLUMNS = [c for c in COLUMNS if c != '액면가']


def rising(code, name, market, rate, cap):
    item = ranking_item(code, name, market, cap, price=10000, change=1000)
    item["krx"]["changeRate"] = str(rate)
    return item


A = rising("010140", "삼성중공업", "KOSPI", 29.98, 1000000000000)
B = rising("196170", "알테오젠", "KOSDAQ", 12.5, 12666021000000)
C = rising("005930", "삼성전자", "KOSPI", 0.16, 1086238565000000)


def test_up_columns_and_order(monkeypatch):
    mock_api(monkeypatch, [[A, B], [C]])

    df = snap.up()

    assert list(df.columns) == UP_COLUMNS
    assert df['종목코드'].tolist() == ['010140', '196170', '005930']  # by 등락률
    assert df['N'].tolist() == [1, 2, 3]
    assert list(df.index) == [0, 1, 2]
    assert df['등락률'].tolist() == pytest.approx([0.2998, 0.125, 0.0016])
    assert df.loc[2, '시가총액'] == pytest.approx(10862385.65)  # 억원, same units as marcap()


@pytest.mark.parametrize("market, expected", [("KRX", None), ("kosdaq", "KOSDAQ")])
def test_up_requests_gainers_ranking(monkeypatch, market, expected):
    requests_made = mock_api(monkeypatch, [[A]])

    snap.up(market)

    url, params = requests_made[0]
    assert url == "https://stock.naver.com/api/domestic/market/stock/ranking"
    assert params["listingType"] == "changeRateDescUpAll"
    assert params.get("marketType") == expected


def test_up_no_rising_stocks(monkeypatch):
    mock_api(monkeypatch, [[]])

    df = snap.up()

    assert df.empty
    assert list(df.columns) == UP_COLUMNS
