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


def test_is_marketindex_symbol():
    assert naver.is_marketindex_symbol('04020000', 'KRX')
    assert naver.is_marketindex_symbol('M04020000', 'NAVER')
    assert naver.is_marketindex_symbol('OIL_GSL,OIL_LO', 'NAVER')
    assert not naver.is_marketindex_symbol('OIL_GSL', 'KRX')
    assert not naver.is_marketindex_symbol('04020000', 'NAVER')
    assert not naver.is_marketindex_symbol('M04020000', None)
    assert not naver.is_marketindex_symbol('005930', 'KRX')
    assert not naver.is_marketindex_symbol('', 'NAVER')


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


def test_naver_oil_symbols(monkeypatch):
    mock_api(monkeypatch, {
        'OIL_GSL': [[gold('2026-12-08', '1,852.17', '0.10')]],
        'OIL_LO': [[gold('2026-12-08', '1,840.15', '0.05')]],
    })
    df = fdr.DataReader('NAVER:OIL_GSL', '2026-12-01', '2026-12-31')
    assert df['Close'].iloc[-1] == 1852.17
    assert df[['Open', 'High', 'Low']].isna().all().all()

    df = fdr.DataReader('NAVER:OIL_GSL,OIL_LO', '2026-12-01', '2026-12-31')
    assert list(df.columns) == ['OIL_GSL', 'OIL_LO']
    assert df.loc['2026-12-08', 'OIL_LO'] == 1840.15
