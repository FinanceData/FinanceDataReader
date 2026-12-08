import pandas as pd

import FinanceDataReader as fdr
from FinanceDataReader.naver import data as naver
from test_naver_bond import mock_api


def gold(date, close, ratio='0.00'):
    # 네이버 국내 금 시세는 시가/고가/저가가 '0', 숫자에 콤마가 들어있다
    return {
        'localTradedAt': f'{date}T00:00:00+09:00',
        'closePrice': close,
        'openPrice': '0',
        'highPrice': '0',
        'lowPrice': '0',
        'fluctuations': '0',
        'fluctuationsRatio': ratio,
    }


def test_is_gold_symbol():
    assert naver.is_gold_symbol('04020000')
    assert naver.is_gold_symbol('M04020000')
    assert not naver.is_gold_symbol('005930')
    assert not naver.is_gold_symbol('')


def test_krx_gold_symbol(monkeypatch):
    requested = mock_api(monkeypatch, {'M04020000': [[
        gold('2026-12-08', '161,400', '1.04'),
        gold('2026-12-07', '159,740', '3.00'),
    ]]})
    df = fdr.DataReader('KRX:04020000', '2026-12-01', '2026-12-31')

    assert requested[0][0] == 'M04020000'
    assert list(df.index) == [pd.Timestamp('2026-12-07'), pd.Timestamp('2026-12-08')]
    assert list(df['Close']) == [159740, 161400]
    assert df['Change'].iloc[-1] == 0.0104
    assert df[['Open', 'High', 'Low']].isna().all().all()


def test_naver_gold_symbol(monkeypatch):
    mock_api(monkeypatch, {'M04020000': [[gold('2026-12-08', '161,400')]]})
    df = fdr.DataReader('NAVER:M04020000', '2026-12-01', '2026-12-31')
    assert df['Close'].iloc[-1] == 161400
