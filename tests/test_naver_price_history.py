import pandas as pd
import pytest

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
        item('19900302', 423, open_=430, high=432, low=420, volume=26240),
        item('19900303', 420, open_=423, high=425, low=418, volume=41900),
    ])
    df = fdr.DataReader('005930', '1990-03-01', '1990-03-31')

    url, params = requested[0]
    assert url == 'https://api.stock.naver.com/chart/domestic/item/005930/day'
    assert params['endDateTime'] == '199003310000'
    assert list(df.index) == [pd.Timestamp('1990-03-02'), pd.Timestamp('1990-03-03')]
    assert list(df.columns) == ['Open', 'High', 'Low', 'Close', 'Volume', 'Change']
    assert df.loc['1990-03-02'].tolist()[:5] == [430, 432, 420, 423, 26240]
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


def test_stock_price_drops_unadjusted_rows_before_1990_03(monkeypatch):
    # 네이버 일봉의 1990-01-03 ~ 1990-02-28 은 여러 종목에서 수정되지 않은 가격이다
    mock_api(monkeypatch, [
        item('19900227', 43900), item('19900228', 43500),
        item('19900302', 423), item('19900303', 420),
    ])
    df = fdr.DataReader('005930', '1990-01-01', '1990-03-31')

    assert list(df.index) == [pd.Timestamp('1990-03-02'), pd.Timestamp('1990-03-03')]
    assert pd.isna(df['Change'].iloc[0])  # 1990-02-28 의 수정 전 종가와 비교하지 않는다
    assert df['Change'].iloc[1] == 420 / 423 - 1


def test_stock_price_only_unadjusted_rows_returns_empty(monkeypatch):
    mock_api(monkeypatch, [item('19900103', 44800), item('19900104', 45300)])
    df = fdr.DataReader('005930', '1990-01-01', '1990-01-31')

    assert df.empty
    assert list(df.columns) == ['Open', 'High', 'Low', 'Close', 'Volume', 'Change']

def test_stock_prices_with_a_failed_request_keep_the_valid_one(monkeypatch):
    mock_api(monkeypatch, {'005930': [item('20261207', 186100), item('20261208', 186200)], '000660': None})
    df = fdr.DataReader('005930,000660', '2026-12-07', '2026-12-08')

    assert list(df.columns) == ['005930', '000660']
    assert list(df['005930']) == [186100, 186200]
    assert df['000660'].isna().all()
