import pandas as pd

import FinanceDataReader as fdr
from FinanceDataReader import data as fdr_data


def mock_krx_cache(monkeypatch, df):
    calls = []

    class Reader:
        def __init__(self, symbol, start=None, end=None):
            calls.append((symbol, start, end))

        def read(self):
            return df.copy()

    def no_yahoo(*args, **kwargs):
        raise AssertionError('^KS200 must not be read from Yahoo')

    monkeypatch.setattr(fdr_data, 'KrxIndexReaderCache', Reader)
    monkeypatch.setattr(fdr_data, 'YahooDailyReader', no_yahoo)
    return calls


def test_caret_ks200_reads_krx_ks200(monkeypatch):
    df = pd.DataFrame(
        {'Close': [1352.54, 1370.73], 'Open': [1352.07, 1356.86], 'High': [1377.12, 1404.10],
         'Low': [1311.25, 1325.41], 'Volume': [169408387, 141472156]},
        index=pd.to_datetime(['2026-06-29', '2026-06-30']),
    )
    calls = mock_krx_cache(monkeypatch, df)

    result = fdr.DataReader('^KS200', '20260601', '20260701')

    assert calls == [('ks200', '20260601', '20260701')]
    assert {'Open', 'High', 'Low', 'Close', 'Volume', 'Adj Close'} <= set(result.columns)
    assert result['Adj Close'].tolist() == result['Close'].tolist()
    assert not result.isna().any().any()


def test_caret_ks200_empty_cache(monkeypatch):
    mock_krx_cache(monkeypatch, pd.DataFrame())

    result = fdr.DataReader('^ks200', '2026-06-01', '2026-07-01')

    assert result.empty
