'''
KRX 데이터는 별도 인증 없이 fdr_krx_data_cache 를 통해서만 가져온다.
캐시에 없는 데이터는 data.krx.co.kr 에 직접 요청하지 않고 대체 방법을 알려주는 오류를 낸다.
'''
import pandas as pd
import pytest

import FinanceDataReader as fdr
from FinanceDataReader.krx import data as krx_data
from FinanceDataReader.krx import snap as krx_snap


@pytest.fixture(autouse=True)
def no_krx_requests(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError('must not request data.krx.co.kr')
    monkeypatch.setattr(krx_data.requests, 'post', fail)
    monkeypatch.setattr(krx_snap.requests, 'post', fail)


@pytest.mark.parametrize('symbol, match', [
    ('KRX:005930', 'YAHOO:005930.KS'),
    ('KRX-DETAIL:005930', 'YAHOO:005930.KQ'),
    ('KRX-DELISTING:036360', 'StockListing'),
    ('KRX-INDEX:1005', 'KRX-INDEX:1001'),
])
def test_not_cached_symbols_raise(symbol, match):
    with pytest.raises(ValueError, match=match):
        fdr.DataReader(symbol, '2023-01-01', '2023-01-31')


@pytest.mark.parametrize('symbol, cache_name', [
    ('KRX:KOSPI', 'ks11'),
    ('KRX:KS200', 'ks200'),
    ('KRX-INDEX:1001', 'ks11'),
    ('KRX-INDEX:2001', 'kq11'),
    ('KRX-INDEX:1028', 'ks200'),
])
def test_krx_index_symbols_read_cache(monkeypatch, symbol, cache_name):
    read = []

    class FakeCache:
        def __init__(self, name, start, end):
            read.append(name)

        def read(self):
            return pd.DataFrame({'Close': [1.0]}, index=pd.DatetimeIndex(['2023-01-02'], name='Date'))

    monkeypatch.setattr(krx_data, 'KrxIndexReaderCache', FakeCache)
    df = fdr.DataReader(symbol, '2023-01-01', '2023-01-31')
    assert read == [cache_name]
    assert len(df) == 1


def test_index_stock_1001_reads_latest_cache(monkeypatch):
    from FinanceDataReader.krx import listing
    urls = []

    def read_cache_csv(url, **kwargs):
        urls.append(url)
        if len(urls) < 3: # 최근 이틀은 아직 캐시 파일이 없다
            raise OSError('404')
        return pd.DataFrame({'Code': ['005930'], 'Name': ['삼성전자'], 'Close': [184000]})

    monkeypatch.setattr(listing, '_read_cache_csv', read_cache_csv)
    df = fdr.SnapDataReader('KRX/INDEX/STOCK/1001')

    assert list(df['Code']) == ['005930']
    assert len(urls) == 3
    assert all('/data/snap/index_stock_1001/' in u for u in urls)


def test_index_stock_not_cached_raises():
    with pytest.raises(ValueError, match='KRX/INDEX/STOCK/1001'):
        fdr.SnapDataReader('KRX/INDEX/STOCK/1028')
