import pandas as pd
import pytest

import FinanceDataReader as fdr
from FinanceDataReader.naver import data as naver


def item(date, close, open_=None, high=None, low=None, ratio='0.00'):
    return {
        'localTradedAt': f'{date}T16:05:41+09:00',
        'closePrice': close,
        'openPrice': open_ or close,
        'highPrice': high or close,
        'lowPrice': low or close,
        'fluctuations': '0.0000',
        'fluctuationsRatio': ratio,
    }


def mock_api(monkeypatch, pages):
    '''pages: {symbol: [page1 items, page2 items, ...]} (최신 날짜부터)'''
    requested = []

    def get(url, params=None, headers=None, **kwargs):
        symbol = url.rsplit('/', 2)[-2]
        requested.append((symbol, params['page'], params['pageSize']))
        symbol_pages = pages[symbol]
        items = symbol_pages[params['page'] - 1] if params['page'] <= len(symbol_pages) else []

        class Response:
            text = 'x'

            def raise_for_status(self):
                pass

            def json(self):
                return items

        return Response()

    monkeypatch.setattr(naver.requests, 'get', get)
    monkeypatch.setattr(naver, '_BOND_PAGE_SIZE', 2)
    return requested


KR10 = [
    [item('2026-12-07', '3.8960', '3.9120', '3.9270', '3.8790', '-0.87'),
     item('2026-12-04', '3.9300', ratio='-0.63')],
    [item('2026-12-03', '3.9550'), item('2026-12-02', '3.9600')],
    [item('2026-12-01', '3.9700')],
]


@pytest.mark.parametrize('symbol', ['KR10YT=RR', 'INVESTING:KR10YT=RR', 'NAVER:KR10YT=RR', 'kr10yt=rr'])
def test_bond_symbol_routes_to_naver(monkeypatch, symbol):
    requested = mock_api(monkeypatch, {'KR10YT=RR': KR10})

    df = fdr.DataReader(symbol, '2026-12-01', '2026-12-31')

    assert list(df.columns) == ['Open', 'High', 'Low', 'Close', 'Change']
    assert list(df.index) == list(pd.to_datetime(['2026-12-01', '2026-12-02', '2026-12-03', '2026-12-04', '2026-12-07']))
    last = df.loc['2026-12-07']
    assert (last['Open'], last['High'], last['Low'], last['Close']) == (3.912, 3.927, 3.879, 3.896)
    assert last['Change'] == pytest.approx(-0.0087)
    assert [p for _, p, _ in requested] == [1, 2, 3]


def test_stops_paging_once_past_start(monkeypatch):
    requested = mock_api(monkeypatch, {'KR10YT=RR': KR10})

    df = fdr.DataReader('KR10YT=RR', '2026-12-04', '2026-12-05')

    assert list(df.index) == [pd.Timestamp('2026-12-04')]
    assert [p for _, p, _ in requested] == [1, 2]


def test_multiple_bond_symbols_merge_close(monkeypatch):
    kr1 = [[item('2026-12-07', '3.6960'), item('2026-12-04', '3.7000')], []]
    mock_api(monkeypatch, {'KR10YT=RR': KR10, 'KR1YT=RR': kr1})

    df = fdr.DataReader('KR1YT=RR,KR10YT=RR', '2026-12-04', '2026-12-07')

    assert list(df.columns) == ['KR1YT=RR', 'KR10YT=RR']
    assert df.loc['2026-12-07'].tolist() == [3.696, 3.896]


def test_unknown_bond_symbol_returns_empty(monkeypatch):
    mock_api(monkeypatch, {'XX10YT=RR': [[]]})

    df = fdr.DataReader('XX10YT=RR', '2026-12-01', '2026-12-31')

    assert df.empty
    assert list(df.columns) == ['Open', 'High', 'Low', 'Close', 'Change']


@pytest.mark.parametrize('symbol', ['005930', 'AAPL', 'USD/KRW', 'US10YT', 'KR10YT'])
def test_non_bond_symbols_are_not_bond(symbol):
    assert not naver.is_bond_symbol(symbol)
