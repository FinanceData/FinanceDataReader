import io
from datetime import datetime, timedelta
import pandas as pd
import requests
import warnings
from FinanceDataReader.krx._http import krx_json, krx_last_trading_date, krx_request

# 이전 버전의 컬럼 이름(오타) -> 현재 컬럼 이름
_LEGACY_COLUMNS = {'ChagesRatio': 'ChangesRatio'}


class _KrxListingFrame(pd.DataFrame):
    '''
    KRX 종목 목록 DataFrame.
    컬럼은 'ChangesRatio' 하나만 있지만, 이전 이름 'ChagesRatio'(오타)로 읽는 코드도
    df['ChagesRatio'], df[['Code', 'ChagesRatio']], df.ChagesRatio 형태로 계속 동작합니다.
    이전 이름으로 읽으면 FutureWarning 을 냅니다.
    '''

    @property
    def _constructor(self):
        return _KrxListingFrame

    def _resolve_legacy(self, key):
        if isinstance(key, str) and key in _LEGACY_COLUMNS and key not in self.columns:
            new_key = _LEGACY_COLUMNS[key]
            warnings.warn(f"'{key}' is deprecated, use '{new_key}' instead",
                          FutureWarning, stacklevel=3)
            return new_key
        return key

    def __getitem__(self, key):
        if isinstance(key, str):
            key = self._resolve_legacy(key)
        elif isinstance(key, list):
            key = [self._resolve_legacy(k) for k in key]
        return super().__getitem__(key)

    def __getattr__(self, name):
        if name in _LEGACY_COLUMNS:
            return self[name]
        return super().__getattr__(name)


def _with_legacy_change_ratio(df):
    '''
    등락률 컬럼은 'ChangesRatio' 입니다.
    이전 이름 'ChagesRatio'(오타)로 읽는 코드도 동작하도록 _KrxListingFrame 으로 감쌉니다.
    '''
    return _KrxListingFrame(df)

def _krx_all_stocks(market_id='ALL'):
    '''
    [12001] 전종목 시세 (가장 최근 거래일)
    * market_id: 'ALL'=전체, 'STK'=KOSPI, 'KSQ'=KOSDAQ, 'KNX'=KONEX
    '''
    data = {
        'bld': 'dbms/MDC/STAT/standard/MDCSTAT01501',
        'mktId': market_id,
        'trdDd': krx_last_trading_date().strftime('%Y%m%d'),
        'share': '1',
        'money': '1',
        'csvxls_isNo': 'false',
    }
    df = pd.DataFrame(krx_json(data)['OutBlock_1'])
    if len(df) == 0:
        raise ValueError(f"KRX returned no stocks for {data['trdDd']}")
    return df


class KrxMarcapListing:
    def __init__(self, market):
        self.market = market

    def read(self):
        mkt_map = {'KRX-MARCAP':'ALL', 'KRX':'ALL', 'KOSPI':'STK', 'KOSDAQ':'KSQ', 'KONEX':'KNX'}
        if self.market not in mkt_map:
            raise ValueError(f"market shoud be one of {list(mkt_map.keys())}")

        df = _krx_all_stocks(mkt_map[self.market])
        numeric_cols = ['TDD_CLSPRC', 'CMPPREVDD_PRC', 'FLUC_RT', 'TDD_OPNPRC', 'TDD_HGPRC', 'TDD_LWPRC',
                        'ACC_TRDVOL', 'ACC_TRDVAL', 'MKTCAP', 'LIST_SHRS']
        for col in numeric_cols:
            df[col] = pd.to_numeric(df[col].str.replace(',', ''), errors='coerce')
        df['SECT_TP_NM'] = df['SECT_TP_NM'].mask(df['SECT_TP_NM'] == '')

        df = df.sort_values('MKTCAP', ascending=False)
        cols_map = {'ISU_SRT_CD':'Code', 'ISU_ABBRV':'Name', 
                    'TDD_CLSPRC':'Close', 'SECT_TP_NM': 'Dept', 'FLUC_TP_CD':'ChangeCode', 
                    'CMPPREVDD_PRC':'Changes', 'FLUC_RT':'ChangesRatio', 'ACC_TRDVOL':'Volume',
                    'ACC_TRDVAL':'Amount', 'TDD_OPNPRC':'Open', 'TDD_HGPRC':'High', 'TDD_LWPRC':'Low',
                    'MKTCAP':'Marcap', 'LIST_SHRS':'Stocks', 'MKT_NM':'Market', 'MKT_ID': 'MarketId' }
        df = df.rename(columns=cols_map)
        df = _with_legacy_change_ratio(df)
        df = df.reset_index(drop=True)
        df.attrs = {'exchange':'KRX', 'source':'KRX', 'data':'LISTINGS'}
        return df


_KIND_COLUMNS = ['Industry', 'Products', 'ListingDate', 'SettleMonth', 'Representative', 'HomePage', 'Region']

def _kind_corp_list():
    '''
    KIND 상장법인목록 (업종, 주요제품, 상장일, 대표자 등)
    '''
    url = 'https://kind.krx.co.kr/corpgeneral/corpList.do?method=download&searchType=13'
    r = krx_request('GET', url)
    r.raise_for_status()
    df = pd.read_html(io.StringIO(r.text), header=0, converters={'종목코드': str}, flavor='lxml')[0]
    df = df.rename(columns={
        '종목코드':'Code', '업종':'Industry', '주요제품':'Products', '상장일':'ListingDate',
        '결산월':'SettleMonth', '대표자명':'Representative', '홈페이지':'HomePage', '지역':'Region',
    })
    df['Code'] = df['Code'].str.zfill(6)
    df['ListingDate'] = pd.to_datetime(df['ListingDate'], errors='coerce')
    return df[['Code'] + _KIND_COLUMNS]

def _merge_kind_corp_list(df):
    '''
    KIND 상장법인목록의 컬럼을 붙인다. KIND 는 클라우드 등 일부 환경의 접속을 거부(403)하므로,
    조회하지 못하면 경고하고 해당 컬럼을 빈 값으로 둔다
    '''
    try:
        return df.merge(_kind_corp_list(), how='left', on='Code')
    except (requests.RequestException, ValueError, KeyError) as e: # 접속 실패, 표가 없는 페이지, 컬럼 변경
        warnings.warn(f"KIND (kind.krx.co.kr) corporation list is not available, so {_KIND_COLUMNS} are empty. "
                      f"KIND 상장법인목록을 조회하지 못해 해당 컬럼을 빈 값으로 반환합니다. ({type(e).__name__}: {e})",
                      UserWarning, stacklevel=4) # StockListing() 을 호출한 줄을 가리킨다
        df = df.assign(**{col: None for col in _KIND_COLUMNS})
        df['ListingDate'] = pd.to_datetime(df['ListingDate'])
        return df


class KrxStockListing: # descriptive information
    def __init__(self, market):
        self.market = market

    def read(self):
        mkt_list = ['KRX-DESC', 'KOSPI-DESC', 'KOSDAQ-DESC', 'KONEX-DESC']
        if self.market not in mkt_list:
            raise ValueError(f"market shoud be one of {mkt_list}")

        # 주식종목검색 (Code, Name, Market)
        df = pd.DataFrame(krx_json({'bld': 'dbms/comm/finder/finder_stkisu'})['block1'])
        df = df.rename(columns={'short_code':'Code', 'codeName':'Name', 'marketEngName':'Market'})
        df = df[['Code', 'Name', 'Market']]

        # 전종목 시세의 소속부 (Sector)
        df_sector = _krx_all_stocks().rename(columns={'ISU_SRT_CD':'Code', 'SECT_TP_NM':'Sector'})[['Code', 'Sector']]
        df_sector['Sector'] = df_sector['Sector'].mask(df_sector['Sector'] == '')

        df = _merge_kind_corp_list(df.merge(df_sector, how='left', on='Code'))
        if self.market != 'KRX-DESC':
            df = df[df['Market'] == self.market.replace('-DESC', '')]
        df = df.drop_duplicates(subset='Code').reset_index(drop=True)
        df.attrs = {'exchange':'KRX', 'source':'KRX', 'data':'LISTINGS'}
        return df

def _krx_delisting_2years(from_date, to_date):
    data = {
        'bld': 'dbms/MDC/STAT/issue/MDCSTAT23801',
        'mktId': 'ALL',
        'isuCd': 'ALL',
        'isuCd2': 'ALL',
        'strtDd': from_date.strftime("%Y%m%d"),
        'endDd': to_date.strftime("%Y%m%d"),
        'share': '1',
        'csvxls_isNo': 'true',
    }
    df = pd.DataFrame(krx_json(data)['output'])
    col_map = {'ISU_CD':'Symbol', 'ISU_NM':'Name', 'MKT_NM':'Market', 
                'SECUGRP_NM':'SecuGroup', 'KIND_STKCERT_TP_NM':'Kind',
                'LIST_DD': 'ListingDate', 'DELIST_DD':'DelistingDate', 'DELIST_RSN_DSC':'Reason', 
                'ARRANTRD_MKTACT_ENFORCE_DD':'ArrantEnforceDate', 'ARRANTRD_END_DD':'ArrantEndDate', 
                'IDX_IND_NM':'Industry', 'PARVAL':'ParValue', 'LIST_SHRS':'ListingShares', 
                'TO_ISU_SRT_CD':'ToSymbol', 'TO_ISU_ABBRV':'ToName' }

    df = df.rename(columns=col_map)
    if len(df):
        df = df.mask(df == '')
        df['ListingDate'] = pd.to_datetime(df['ListingDate'], format='%Y/%m/%d')
        df['DelistingDate'] = pd.to_datetime(df['DelistingDate'], format='%Y/%m/%d')
        df['ArrantEnforceDate'] = pd.to_datetime(df['ArrantEnforceDate'], format='%Y/%m/%d', errors='coerce')
        df['ArrantEndDate'] = pd.to_datetime(df['ArrantEndDate'], format='%Y/%m/%d', errors='coerce')
        df['ParValue'] = pd.to_numeric(df['ParValue'].str.replace(',', ''), errors='coerce')
        df['ListingShares'] = pd.to_numeric(df['ListingShares'].str.replace(',', ''), errors='coerce')
    return df

def _krx_delisting(from_date, to_date):
    df_list = []
    _start = from_date
    _end = _start + pd.DateOffset(years=2) - timedelta(days=1)
    while True: 
        df = _krx_delisting_2years(_start, _end)
        df_list.append(df)
        if to_date <= _end: 
            break
        _start = _end + timedelta(days=1)
        _end = _start + pd.DateOffset(years=2) - timedelta(days=1)

    df = pd.concat(df_list)
    if(len(df) == 0):
        print(f'No data found for KRX Delisting')
        return pd.DataFrame(columns=['Symbol', 'Name', 'Market', 'SecuGroup', 'Kind', 'ListingDate', 'DelistingDate', 'Reason',
                                     'ArrantEnforceDate', 'ArrantEndDate', 'Industry', 'ParValue', 'ListingShares', 'ToSymbol', 'ToName'])
    return df[(from_date <= df['DelistingDate']) & (df['DelistingDate'] <= to_date)]

class KrxDelisting:
    def __init__(self, market, start=None, end=None):
        self.market = market
        self.start = datetime(1960,1,1) if start==None else pd.to_datetime(start)
        self.start = datetime(1960,1,1) if self.start < datetime(1960,1,1) else self.start
        self.end = datetime.today() if end==None else pd.to_datetime(end)
        
    def read(self):
        df = _krx_delisting(self.start, self.end)
        df = df.reset_index(drop=True)
        df.attrs = {'exchange':'KRX', 'source':'KRX', 'data':'LISTINGS'}
        return df
    
class KrxAdministrative:
    def __init__(self, market):
        self.market = market
        
    def read(self):
        url = "https://kind.krx.co.kr/investwarn/adminissue.do?method=searchAdminIssueSub&currentPageSize=5000&forward=adminissue_down"
        r = krx_request('GET', url)
        r.raise_for_status()
        df = pd.read_html(io.StringIO(r.text), header=0, encoding='euc-kr')[0]
        df['지정일'] = pd.to_datetime(df['지정일'])
        col_map = {'종목코드':'Symbol', '종목명':'Name', '지정일':'DesignationDate', '지정사유':'Reason'}
        df = df.rename(columns=col_map)
        df.attrs = {'exchange':'KRX', 'source':'KRX', 'data':'LISTINGS'}
        return df[['Symbol', 'Name', 'DesignationDate', 'Reason']]    
