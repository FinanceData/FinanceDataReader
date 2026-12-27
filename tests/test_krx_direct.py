'''
KRX 직접 조회. KRX 에 요청하지 않고 가짜 응답으로 확인한다
'''
import json
import threading
import time
from datetime import datetime

import pandas as pd
import pytest
import requests

import FinanceDataReader as fdr
from FinanceDataReader.krx import _http
from FinanceDataReader.krx import data as krx_data

BLOCK_PAGE = '<html><head><title>에러페이지</title></head><body>KDM 이용 제한 안내 접속이 일시적으로 제한되었습니다.</body></html>'
KIND_PAGE = '''<table><tr><th>회사명</th><th>종목코드</th><th>업종</th><th>주요제품</th><th>상장일</th>
<th>결산월</th><th>대표자명</th><th>홈페이지</th><th>지역</th></tr>
<tr><td>삼성전자</td><td>005930</td><td>통신 및 방송 장비 제조업</td><td>반도체</td><td>1975-06-11</td>
<td>12월</td><td>홍길동</td><td>http://www.samsung.com</td><td>경기도</td></tr></table>'''


class Response:
    def __init__(self, body, status_code=200):
        self.text = body if isinstance(body, str) else json.dumps(body)
        self.status_code = status_code

    def json(self):
        return json.loads(self.text)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f'{self.status_code} Client Error')


def index_row(date, close='2,500.10'):
    return {'TRD_DD': date, 'CLSPRC_IDX': close, 'FLUC_TP_CD': '1', 'PRV_DD_CMPR': '10.00', 'UPDN_RATE': '0.40',
            'OPNPRC_IDX': '2,490.00', 'HGPRC_IDX': '2,510.00', 'LWPRC_IDX': '2,480.00',
            'ACC_TRDVOL': '1,000', 'ACC_TRDVAL': '2,000', 'MKTCAP': '3,000'}


def stock_row(date):
    return {'TRD_DD': date, 'TDD_CLSPRC': '51,900', 'FLUC_TP_CD': '2', 'CMPPREVDD_PRC': '-1,100', 'FLUC_RT': '-2.08',
            'TDD_OPNPRC': '53,000', 'TDD_HGPRC': '53,900', 'TDD_LWPRC': '51,800', 'ACC_TRDVOL': '39,565,391',
            'ACC_TRDVAL': '2,078,017,927,600', 'MKTCAP': '333,163,022,250,000', 'LIST_SHRS': '6,419,324,700'}


def listing_row(code, market='KOSPI', market_id='STK', dept='', marcap='1,000'):
    return {'ISU_SRT_CD': code, 'ISU_CD': f'KR7{code}003', 'ISU_ABBRV': f'종목{code}', 'MKT_NM': market, 'SECT_TP_NM': dept,
            'TDD_CLSPRC': '70,000', 'FLUC_TP_CD': '1', 'CMPPREVDD_PRC': '100', 'FLUC_RT': '0.14', 'TDD_OPNPRC': '69,900',
            'TDD_HGPRC': '70,500', 'TDD_LWPRC': '69,500', 'ACC_TRDVOL': '123', 'ACC_TRDVAL': '8,610,000',
            'MKTCAP': marcap, 'LIST_SHRS': '1,000', 'MKT_ID': market_id}


@pytest.fixture
def krx(monkeypatch):
    '''bld(화면 코드) -> 응답. 보낸 요청은 krx.requests 에 쌓인다'''
    class Krx(dict):
        requests = []

    fake = Krx()
    fake.requests = []

    def request(method, url, data=None, params=None, **kwargs):
        assert url.startswith('https://')
        key = (data or params or {}).get('bld') or (params or {}).get('key') or url
        fake.requests.append((key, data or params))
        body = next((v for k, v in fake.items() if k in key), {'output': [], 'block1': [], 'OutBlock_1': []})
        return body if isinstance(body, Response) else Response(body)

    fake['B128'] = {'result': {'output': [{'max_work_dt': '20261224'}]}}
    fake['finder_stkisu'] = {'block1': [
        {'short_code': '005930', 'full_code': 'KR7005930003', 'codeName': '삼성전자', 'marketEngName': 'KOSPI'},
        {'short_code': '091990', 'full_code': 'KR7091990002', 'codeName': '코스닥사', 'marketEngName': 'KOSDAQ'}]}
    fake['finder_listdelisu'] = {'block1': [{'short_code': '036360', 'full_code': 'KR7036360006'}]}
    monkeypatch.setattr(_http.requests, 'request', request)
    monkeypatch.setattr(krx_data, '__KRX_CODES', pd.DataFrame())
    monkeypatch.setattr(krx_data, '__KRX_DELISTED_CODES', pd.DataFrame())
    return fake


INDEX_COLUMNS = ['Close', 'UpDown', 'Comp', 'Change', 'Open', 'High', 'Low', 'Volume', 'Amount', 'MarCap']


@pytest.mark.parametrize('symbol, idx', [
    ('KS11', ('1', '001')), ('kospi', ('1', '001')), ('KQ11', ('2', '001')), ('KPI200', ('1', '028')),
    ('KRX:KS11', ('1', '001')), ('KRX-INDEX:2001', ('2', '001')), ('KRX-INDEX:5302', ('5', '302')),
])
def test_index_price(krx, symbol, idx):
    krx['MDCSTAT00301'] = {'output': [index_row('2023/01/03'), index_row('2023/01/02')]}
    df = fdr.DataReader(symbol, '2023-01-01', '2023-01-31')

    assert list(df.columns) == INDEX_COLUMNS
    assert list(df.index) == [pd.Timestamp('2023-01-02'), pd.Timestamp('2023-01-03')]
    assert df['Close'].iloc[0] == 2500.10 and df['Change'].iloc[0] == pytest.approx(0.004)
    assert [(d['indIdx'], d['indIdx2']) for _, d in krx.requests] == [idx]


def test_stock_price(krx):
    krx['MDCSTAT01701'] = {'output': [stock_row('2018/05/04')]}
    df = fdr.DataReader('KRX:005930', '2018-05-01', '2018-05-10')

    assert df.loc['2018-05-04', 'Close'] == 51900
    assert df.loc['2018-05-04', 'Comp'] == -1100
    assert krx.requests[-1][1]['isuCd'] == 'KR7005930003'


def test_stock_price_skips_period_without_data(krx):
    fdr.DataReader('KRX:005930', '1980-01-01', '1996-12-31')
    starts = [d['strtDd'] for k, d in krx.requests if 'MDCSTAT01701' in k]
    assert starts == ['19950501']


def test_full_codes_are_requested_once(krx):
    for _ in range(3):
        fdr.DataReader('KRX:005930', '2018-05-01', '2018-05-10')
        fdr.DataReader('KRX-DELISTING:036360', '2008-05-01', '2008-05-10')
    keys = [k for k, _ in krx.requests]
    assert sum('finder' in k for k in keys) == 2


@pytest.mark.parametrize('symbol', ['KS11', '^KS200', 'KRX:005930', 'KRX-DETAIL:005930', 'KRX-DELISTING:036360', 'KRX-INDEX:9999'])
def test_no_data_returns_empty_frame_with_columns(krx, symbol):
    df = fdr.DataReader(symbol, '2026-12-26', '2026-12-27')
    assert df.empty
    assert isinstance(df.index, pd.DatetimeIndex)
    assert 'Close' in df.columns


@pytest.mark.parametrize('symbol', ['KRX:999999', 'KRX-DELISTING:999999'])
def test_unknown_code_raises(krx, symbol):
    with pytest.raises(ValueError, match='999999'):
        fdr.DataReader(symbol, '2023-01-01', '2023-01-31')


def test_desc_listing(krx):
    krx['MDCSTAT01501'] = {'OutBlock_1': [listing_row('005930'), listing_row('091990', 'KOSDAQ', 'KSQ', '우량기업부')]}
    krx['corpList'] = KIND_PAGE
    df = fdr.StockListing('KRX-DESC')

    assert list(df.columns) == ['Code', 'Name', 'Market', 'Sector', 'Industry', 'Products', 'ListingDate',
                                'SettleMonth', 'Representative', 'HomePage', 'Region']
    assert list(df['Code']) == ['005930', '091990']
    assert pd.isna(df['Sector'][0]) and df['Sector'][1] == '우량기업부'
    assert df['ListingDate'][0] == pd.Timestamp('1975-06-11') and pd.isna(df['ListingDate'][1])
    assert list(fdr.StockListing('KOSDAQ-DESC')['Code']) == ['091990']


@pytest.mark.parametrize('page', [
    Response('<html><title>Access Denied</title></html>', 403), # 접속 거부
    '<html><body>점검 중입니다</body></html>', # 표가 없는 페이지
    '<table><tr><th>종목코드</th></tr><tr><td>005930</td></tr></table>', # 컬럼 변경
])
def test_desc_listing_without_kind(krx, page):
    krx['MDCSTAT01501'] = {'OutBlock_1': [listing_row('005930'), listing_row('091990', 'KOSDAQ', 'KSQ', '우량기업부')]}
    krx['corpList'] = page
    with pytest.warns(UserWarning, match='KIND') as record:
        df = fdr.StockListing('KRX-DESC')

    assert record[0].filename == __file__
    assert list(df.columns) == ['Code', 'Name', 'Market', 'Sector', 'Industry', 'Products', 'ListingDate',
                                'SettleMonth', 'Representative', 'HomePage', 'Region']
    assert list(df['Code']) == ['005930', '091990'] and df['Sector'][1] == '우량기업부'
    assert df.loc[:, 'Industry':].isna().all(axis=None)
    assert pd.api.types.is_datetime64_any_dtype(df['ListingDate'])


def test_delisting_listing(krx):
    row = {'ISU_CD': '036360', 'ISU_NM': '3SOFT', 'MKT_NM': 'KOSDAQ', 'SECUGRP_NM': '주권', 'KIND_STKCERT_TP_NM': '보통주',
           'LIST_DD': '2001/01/18', 'DELIST_DD': '2009/04/29', 'DELIST_RSN_DSC': '감사의견거절', 'ARRANTRD_MKTACT_ENFORCE_DD': '',
           'ARRANTRD_END_DD': '', 'IDX_IND_NM': '', 'PARVAL': '500', 'LIST_SHRS': '43,852,794',
           'TO_ISU_SRT_CD': '', 'TO_ISU_ABBRV': ''}
    krx['MDCSTAT23801'] = {'output': [row]}
    df = fdr.StockListing('KRX-DELISTING', '2009-01-01', '2009-12-31')

    assert df.loc[0, 'Symbol'] == '036360' and df.loc[0, 'ListingShares'] == 43852794
    assert pd.isna(df.loc[0, 'ArrantEndDate']) and pd.isna(df.loc[0, 'ToSymbol'])

    krx['MDCSTAT23801'] = {'output': []}
    assert 'Symbol' in fdr.StockListing('KRX-DELISTING', '2009-01-01', '2009-12-31').columns


def test_empty_listing_raises(krx):
    with pytest.raises(ValueError, match='20261224'):
        fdr.StockListing('KRX')


def test_index_snapshots(krx):
    krx['finder_equidx'] = {'block1': [{'full_code': '2', 'short_code': '001', 'codeName': '코스닥', 'marketName': 'KOSDAQ'},
                                       {'full_code': '1', 'short_code': '001', 'codeName': '코스피', 'marketName': 'KOSPI'}]}
    krx['MDCSTAT00601'] = {'output': [{'ISU_SRT_CD': '005930', 'ISU_ABBRV': '삼성전자', 'TDD_CLSPRC': '183,700',
                                       'FLUC_TP_CD': '1', 'STR_CMP_PRC': '2,900', 'FLUC_RT': '1.60', 'MKTCAP': '1,000', 'IDX_ID': ''}]}
    assert list(fdr.SnapDataReader('KRX/INDEX/LIST')['Code']) == ['1001', '2001']
    df = fdr.SnapDataReader('KRX/INDEX/STOCK/1028')
    assert df.loc[0, 'Close'] == 183700 and pd.isna(df.loc[0, 'IDX_ID'])
    assert krx.requests[-1][1]['trdDd'] == '20261224'


def test_access_restriction_stops_requests(krx):
    krx['MDCSTAT00301'] = BLOCK_PAGE
    with pytest.raises(_http.KrxAccessRestrictedError, match='restricted access from this IP'):
        fdr.DataReader('KS11', '2010-01-01', '2026-12-24')
    # 차단된 뒤에는 KRX 에 다시 요청하지 않는다
    with pytest.raises(_http.KrxAccessRestrictedError):
        fdr.StockListing('KRX')
    assert len(krx.requests) == 1


def test_error_message_has_status_and_code(krx):
    krx['MDCSTAT00301'] = Response('LOGOUT', 400)
    with pytest.raises(ValueError, match=r'HTTP 400\) LOGOUT'):
        fdr.DataReader('KS11', '2023-01-01', '2023-01-31')


def test_requests_are_sequential_with_interval(monkeypatch):
    monkeypatch.setattr(_http, '_MIN_INTERVAL', 0.05)
    monkeypatch.setattr(_http, '_last_request', None)
    spans = []

    def request(*args, **kwargs):
        start = time.monotonic()
        time.sleep(0.01)
        spans.append((start, time.monotonic()))
        return Response({'output': []})

    monkeypatch.setattr(_http.requests, 'request', request)
    threads = [threading.Thread(target=_http.krx_json, args=({'bld': 'x'},)) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]

    assert len(spans) == 4
    # 시계 해상도(Windows 약 16ms)만큼의 오차를 허용한다
    assert all(b[0] - a[1] >= 0.03 for a, b in zip(spans, spans[1:]))
