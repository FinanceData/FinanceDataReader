import pandas as pd

import FinanceDataReader as fdr
from FinanceDataReader.naver import data as naver

# Shape of fchart.stock.naver.com/sise.nhn?timeframe=day responses: date|open|high|low|close|volume
FCHART = """<?xml version="1.0" encoding="EUC-KR" ?>
<protocol>
<chartdata symbol="KOSPI" name="KOSPI" count="2" timeframe="day" precision="2" origintime="19900103">
<item data="20261207|5341.38|5341.44|5128.12|5223.94|198678" />
<item data="20261208|5113.64|5328.41|5105.98|5328.41|213744" />
</chartdata>
</protocol>
"""


def item(date, close, open_=None, high=None, low=None, volume=0):
    return {
        'localDate': date,
        'closePrice': float(close),
        'openPrice': float(open_ or close),
        'highPrice': float(high or close),
        'lowPrice': float(low or close),
        'accumulatedTradingVolume': volume,
        'foreignRetentionRate': 0.0,
    }


def mock_api(monkeypatch, items=(), text=''):
    requested = []

    def get(url, params=None, headers=None, **kwargs):
        requested.append((url, params))

        class Response:
            def raise_for_status(self):
                pass

            def json(self):
                # items: 응답 목록, 또는 {종목코드: 응답 목록}
                return list(items.get(url.split('/')[-2], [])) if isinstance(items, dict) else list(items)

        Response.text = text
        return Response()

    monkeypatch.setattr(naver.requests, 'get', get)
    return requested


def test_stock_price_older_than_3000_trading_days(monkeypatch):
    requested = mock_api(monkeypatch, [
        item('19900103', 44800, open_=44000, high=45000, low=43200, volume=26240),
        item('19900104', 45300, open_=45000, high=45800, low=44800, volume=41900),
    ])
    df = fdr.DataReader('005930', '1990-01-01', '1990-01-31')

    url, params = requested[0]
    assert url == 'https://api.stock.naver.com/chart/domestic/item/005930/day'
    assert params['endDateTime'] == '199001310000'
    assert list(df.index) == [pd.Timestamp('1990-01-03'), pd.Timestamp('1990-01-04')]
    assert list(df.columns) == ['Open', 'High', 'Low', 'Close', 'Volume', 'Change']
    assert df.loc['1990-01-03'].tolist()[:5] == [44000, 45000, 43200, 44800, 26240]
    assert (df.dtypes[['Open', 'High', 'Low', 'Close', 'Volume']] == 'int64').all()


def test_stock_price_first_row_keeps_change_from_previous_day(monkeypatch):
    requested = mock_api(monkeypatch, [item('20261204', 188800), item('20261207', 186100)])
    df = fdr.DataReader('NAVER:005930', '2026-12-07', '2026-12-07')

    # 시작일 이전 거래일까지 받아야 시작일의 Change 를 계산할 수 있다
    assert requested[0][1]['startDateTime'] < '202612040000'
    assert list(df.index) == [pd.Timestamp('2026-12-07')]
    assert df['Change'].iloc[0] == 186100 / 188800 - 1


def test_stock_price_invalid_symbol_returns_empty(monkeypatch):
    mock_api(monkeypatch, [])
    df = fdr.DataReader('999999', '2026-12-01', '2026-12-08')

    assert df.empty
    assert list(df.columns) == ['Open', 'High', 'Low', 'Close', 'Volume', 'Change']


def test_stock_prices_with_an_invalid_symbol_keep_the_valid_one(monkeypatch):
    mock_api(monkeypatch, {'005930': [item('20261207', 186100), item('20261208', 186200)]})
    df = fdr.DataReader('005930,999999', '2026-12-07', '2026-12-08')

    assert list(df.columns) == ['005930', '999999']
    assert list(df['005930']) == [186100, 186200]
    assert df['999999'].isna().all()


def test_index_symbol_still_reads_fchart(monkeypatch):
    requested = mock_api(monkeypatch, text=FCHART)
    df = fdr.DataReader('NAVER:KOSPI', '2026-12-01', '2026-12-08')

    assert requested[0][0].startswith('https://fchart.stock.naver.com/sise.nhn')
    assert requested[0][0].endswith('symbol=KOSPI')
    assert df.loc['2026-12-08', 'Close'] == 5328.41
