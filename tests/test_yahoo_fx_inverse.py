import pandas as pd
import pytest

import FinanceDataReader as fdr

from test_yahoo_duplicate_dates import COLUMNS, chart_response, mock_charts


def empty_response():
    # Yahoo 가 과거 데이터가 없는 통화쌍에 돌려주는 응답 (timestamp/quote 없음)
    return {'chart': {'result': [{'meta': {}, 'indicators': {'quote': [{}]}}], 'error': None}}


KRWCNY = chart_response(
    ['2026-11-02 00:00:00', '2026-11-03 00:00:00'],
    [
        [0.0050, 0.0051, 0.0049, 0.0050, 0, 0.0050],
        [0.0040, 0.0050, 0.0040, 0.0040, 0, 0.0040],
    ],
)


def test_cny_krw_falls_back_to_inverse_pair(monkeypatch):
    requested = mock_charts(monkeypatch, {'CNYKRW=X': empty_response(), 'KRWCNY=X': KRWCNY})

    df = fdr.DataReader('CNY/KRW', '2026-11-01', '2026-11-30')

    assert [u.split('/')[-1].split('?')[0] for u in requested] == ['CNYKRW=X', 'KRWCNY=X']
    assert list(df.columns) == COLUMNS
    assert list(df.index) == [pd.Timestamp('2026-11-02'), pd.Timestamp('2026-11-03')]
    first = df.loc['2026-11-02']
    assert first['Open'] == pytest.approx(200.0)
    assert first['Close'] == pytest.approx(200.0)
    assert first['High'] == pytest.approx(1 / 0.0049)  # 역방향의 Low 가 High
    assert first['Low'] == pytest.approx(1 / 0.0051)   # 역방향의 High 가 Low
    assert df.loc['2026-11-03', 'Adj Close'] == pytest.approx(250.0)
    assert (df['High'] >= df['Low']).all()


def test_cny_krw_single_live_row_falls_back(monkeypatch):
    # 기간에 오늘이 포함되면 CNYKRW=X 는 당일 시세 1개만 돌려줍니다
    live = chart_response(['2026-11-03 09:00:00'], [[198.0, 199.0, 197.0, 198.0, 0, 198.0]])
    mock_charts(monkeypatch, {'CNYKRW=X': live, 'KRWCNY=X': KRWCNY})

    df = fdr.DataReader('CNY/KRW', '2026-11-01', '2026-11-30')

    assert len(df) == 2


def test_pair_with_history_does_not_fall_back(monkeypatch):
    eurkrw = chart_response(
        ['2026-11-02 00:00:00', '2026-11-03 00:00:00'],
        [[1500.0, 1510.0, 1490.0, 1505.0, 0, 1505.0]] * 2,
    )
    requested = mock_charts(monkeypatch, {'EURKRW=X': eurkrw})

    df = fdr.DataReader('EUR/KRW', '2026-11-01', '2026-11-30')

    assert len(requested) == 1
    assert df['Close'].tolist() == [1505.0, 1505.0]


def test_symbol_without_data_returns_empty_frame(monkeypatch):
    mock_charts(monkeypatch, {'XYZQ': empty_response()})

    df = fdr.DataReader('XYZQ', '2026-11-01', '2026-11-30')

    assert df.empty
    assert list(df.columns) == COLUMNS


def test_added_currency_falls_back_to_inverse_pair(monkeypatch):
    requested = mock_charts(monkeypatch, {'HKDKRW=X': empty_response(), 'KRWHKD=X': KRWCNY})

    df = fdr.DataReader('HKD/KRW', '2026-11-01', '2026-11-30')

    assert [u.split('/')[-1].split('?')[0] for u in requested] == ['HKDKRW=X', 'KRWHKD=X']
    assert df.loc['2026-11-02', 'Close'] == pytest.approx(200.0)
