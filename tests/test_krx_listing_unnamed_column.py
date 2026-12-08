import io

import pandas as pd

from FinanceDataReader.krx import listing


def test_cache_csv_drops_unnamed_index_column():
    # 캐시 CSV는 BOM과 이름 없는 인덱스 컬럼으로 시작합니다
    csv = '﻿,Code,Name,Market\n0,005930,삼성전자,KOSPI\n1,000660,SK하이닉스,KOSPI\n'

    df = listing._read_cache_csv(io.StringIO(csv), dtype={'Code': str})

    assert list(df.columns) == ['Code', 'Name', 'Market']
    assert df['Code'].tolist() == ['005930', '000660']


def test_cache_csv_without_index_column_is_unchanged():
    csv = 'Code,Name,Market\n005930,삼성전자,KOSPI\n'

    df = listing._read_cache_csv(io.StringIO(csv), dtype={'Code': str})

    assert list(df.columns) == ['Code', 'Name', 'Market']


def test_marcap_listing_cache_has_no_unnamed_column(monkeypatch):
    class Response:
        text = '{"result": {"output": [{"max_work_dt": "20261208"}]}}'

    csv = ('﻿,Code,ISU_CD,Name,Market,Dept,Close,ChangeCode,Changes,ChagesRatio,'
           'Open,High,Low,Volume,Amount,Marcap,Stocks,MarketId\n'
           '0,005930,KR7005930003,삼성전자,KOSPI,,184200,2,-1300,-0.70,'
           '180500,186500,180300,7439306,1365844007300,1076884519593600,5846278608,STK\n')
    read_csv = pd.read_csv
    urls = []

    def fake_read_csv(url, **kwargs):
        urls.append(url)
        return read_csv(io.StringIO(csv), **kwargs)

    monkeypatch.setattr(listing.requests, 'get', lambda *a, **k: Response())
    monkeypatch.setattr(listing.pd, 'read_csv', fake_read_csv)

    df = listing.KrxMarcapListingCache('KOSPI').read()

    assert urls[0].endswith('/listing/krx/2026-12-08.csv')
    assert not [c for c in df.columns if str(c).startswith('Unnamed')]
    assert df.columns[0] == 'Code'
    assert df['Code'].tolist() == ['005930']
