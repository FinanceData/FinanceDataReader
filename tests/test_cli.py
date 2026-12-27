'''
fdr 명령어의 출력. 네트워크 없이 가짜 데이터로 확인한다
'''
import json
from types import SimpleNamespace

import pandas as pd
import pytest

import FinanceDataReader as fdr
from FinanceDataReader import cli
from FinanceDataReader import data as fdr_data


def prices(index_name='Date', times=('2026-12-23', '2026-12-24')):
    return pd.DataFrame({'Close': [1.5, 2.5]}, index=pd.DatetimeIndex(times, name=index_name))


def run(monkeypatch, capsys, argv, result):
    def reader(*args, **kwargs):
        print('message from reader')
        return result
    monkeypatch.setattr(fdr, 'DataReader', reader)
    monkeypatch.setattr(fdr, 'SnapDataReader', reader)
    monkeypatch.setattr(fdr_data, 'StockListing', reader)
    cli.main(argv)
    out, err = capsys.readouterr()
    assert 'message from reader' in err and 'message from reader' not in out
    return out


@pytest.mark.parametrize('index_name', ['Date', None]) # Yahoo 시세의 인덱스에는 이름이 없다
def test_price_json_has_dates(monkeypatch, capsys, index_name):
    df = prices(index_name)
    out = run(monkeypatch, capsys, ['price', 'AAPL', '-f', 'json'], df)
    assert json.loads(out) == [{'Date': '2026-12-23', 'Close': 1.5}, {'Date': '2026-12-24', 'Close': 2.5}]
    assert df.index.name == index_name and isinstance(df.index, pd.DatetimeIndex) # 원본은 그대로


def test_json_keeps_time_and_index_name(monkeypatch, capsys):
    df = prices('체결시각', ('2026-12-24 09:00', '2026-12-24 09:01'))
    rows = json.loads(run(monkeypatch, capsys, ['snap', 'X', '-f', 'json'], df))
    assert [r['체결시각'][:16] for r in rows] == ['2026-12-24T09:00', '2026-12-24T09:01']


def test_empty_price_json(monkeypatch, capsys):
    assert json.loads(run(monkeypatch, capsys, ['price', 'X', '-f', 'json'], prices().iloc[:0])) == []


def test_listing_json_has_no_row_number(monkeypatch, capsys):
    df = pd.DataFrame({'Code': ['005930'], 'Name': ['삼성전자']}, index=[7])
    assert json.loads(run(monkeypatch, capsys, ['listing', 'KRX', '-f', 'json'], df)) == [{'Code': '005930', 'Name': '삼성전자'}]


def test_price_csv(monkeypatch, capsys):
    out = run(monkeypatch, capsys, ['price', 'AAPL', '-f', 'csv'], prices())
    assert out.splitlines()[:2] == ['Date,Close', '2026-12-23,1.5']


def test_unknown_fred_symbol(monkeypatch, capsys):
    monkeypatch.setattr('requests.get', lambda *a, **k: SimpleNamespace(headers={}, status_code=404))
    with pytest.raises(SystemExit) as e:
        cli.main(['price', 'FRED:NOPE', '-f', 'csv'])
    out, err = capsys.readouterr()
    assert e.value.code == 1 and out == ''
    assert 'FRED symbol "NOPE" not found (HTTP 404)' in err
    assert 'Error: no data found for "FRED:NOPE"' in err
