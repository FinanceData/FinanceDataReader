import io
import time
from datetime import datetime, timedelta
import requests
import numpy as np
import pandas as pd
import json
import ssl
import warnings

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


def _read_cache_csv(url, **kwargs):
    '''
    fdr_krx_data_cache 의 CSV를 읽습니다.
    캐시 CSV에 저장된 이름 없는 인덱스 컬럼('Unnamed: 0')은 버립니다.
    '''
    df = pd.read_csv(url, **kwargs)
    unnamed = [c for c in df.columns if str(c).startswith('Unnamed:')]
    return df.drop(columns=unnamed)


def _with_legacy_change_ratio(df):
    '''
    등락률 컬럼은 'ChangesRatio' 입니다.
    이전 이름 'ChagesRatio'(오타)로 읽는 코드도 동작하도록 _KrxListingFrame 으로 감쌉니다.
    '''
    return _KrxListingFrame(df)

class KrxMarcapListingCache:
    def __init__(self, market):
        self.market = market
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': 'https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd'
            }
        
    def read(self):
        url = 'http://data.krx.co.kr/comm/bldAttendant/executeForResourceBundle.cmd?baseName=krx.mdc.i18n.component&key=B128.bld'
        try:
            r = requests.get(url, headers=self.headers)
            j = json.loads(r.text)
        except:
            print(r.text)
            raise ValueError(f"Failed to load data from {url}")
        j = json.loads(requests.get(url, headers=self.headers).text)
        date_str = j['result']['output'][0]['max_work_dt']
        from datetime import datetime
        formatted_date = datetime.strptime(date_str, '%Y%m%d').strftime('%Y-%m-%d')
        
        # https://raw.githubusercontent.com/FinanceData/fdr_krx_data_cache/refs/heads/master/data/listing/krx/2026-03-11.csv
        # 해당 날짜의 데이터를 가져옴
        url = f'https://raw.githubusercontent.com/FinanceData/fdr_krx_data_cache/refs/heads/master/data/listing/krx/{formatted_date}.csv'
        df = _read_cache_csv(url, dtype={'Code': str, 'Dept': str, 'ChangeCode': str, 'MarketId': str})
        if 'ChangesRatio' not in df.columns:
            df = df.rename(columns={'ChagesRatio': 'ChangesRatio'})
        df = _with_legacy_change_ratio(df)

        mkt_map = {'KRX-MARCAP':'ALL', 'KRX':'ALL', 'KOSPI':'STK', 'KOSDAQ':'KSQ', 'KONEX':'KNX'}
        if self.market not in mkt_map:
            raise ValueError(f"market shoud be one of {list(mkt_map.keys())}")
        
        mkt = mkt_map[self.market]
        if mkt != 'ALL':
            df = df[df['MarketId'] == mkt]
            df = df.reset_index(drop=True)

        df.attrs = {'exchange':'KRX', 'source':'KRX', 'data':'LISTINGS'}
        return df


class KrxMarcapListing:
    def __init__(self, market):
        self.market = market
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': 'https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd'
            }
        
    def read(self):
        url = 'http://data.krx.co.kr/comm/bldAttendant/executeForResourceBundle.cmd?baseName=krx.mdc.i18n.component&key=B128.bld'
        try:
            r = requests.get(url, headers=self.headers)
            j = json.loads(r.text)
        except:
            print(r.text)
            raise ValueError(f"Failed to load data from {url}")
        j = json.loads(requests.get(url, headers=self.headers).text)
        date_str = j['result']['output'][0]['max_work_dt']
        
        mkt_map = {'KRX-MARCAP':'ALL', 'KRX':'ALL', 'KOSPI':'STK', 'KOSDAQ':'KSQ', 'KONEX':'KNX'}
        if self.market not in mkt_map:
            raise ValueError(f"market shoud be one of {list(mkt_map.keys())}")
        
        url = 'https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd'
        data = {
            'bld': 'dbms/MDC/STAT/standard/MDCSTAT01501',
            'mktId': mkt_map[self.market], # 'ALL'=전체, 'STK'=KOSPI, 'KSQ'=KOSDAQ, 'KNX'=KONEX
            'trdDd': date_str,
            'share': '1',
            'money': '1',
            'csvxls_isNo': 'false',
        }
        html_text = requests.post(url, headers=self.headers, data=data).text
        j = json.loads(html_text)
        df = pd.DataFrame(j['OutBlock_1'])
        df = df.replace(r',', '', regex=True)
        numeric_cols = ['CMPPREVDD_PRC', 'FLUC_RT', 'TDD_OPNPRC', 'TDD_HGPRC', 'TDD_LWPRC', 
                        'ACC_TRDVOL', 'ACC_TRDVAL', 'MKTCAP', 'LIST_SHRS'] 
        df[numeric_cols] = df[numeric_cols].apply(pd.to_numeric, errors='coerce')
        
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


class KrxStockListingCache: # descriptive information
    def __init__(self, market):
        self.market = market
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': 'https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd'
            }

    def read(self):
        url = 'http://data.krx.co.kr/comm/bldAttendant/executeForResourceBundle.cmd?baseName=krx.mdc.i18n.component&key=B128.bld'
        try:
            r = requests.get(url, headers=self.headers)
            j = json.loads(r.text)
        except:
            print(r.text)
            raise ValueError(f"Failed to load data from {url}")
        date_str = j['result']['output'][0]['max_work_dt']
        formatted_date = datetime.strptime(date_str, '%Y%m%d').strftime('%Y-%m-%d')

        # 'KRX-DESC', 'KOSPI-DESC', 'KOSDAQ-DESC', 'KONEX-DESC'
        mkt_list = ['KRX-DESC', 'KOSPI-DESC', 'KOSDAQ-DESC', 'KONEX-DESC']
        if self.market not in mkt_list:
            raise ValueError(f"market shoud be one of {mkt_list}")

        csv_url = f'https://raw.githubusercontent.com/FinanceData/fdr_krx_data_cache/refs/heads/master/data/listing/desc/{formatted_date}.csv'
        df = _read_cache_csv(csv_url, dtype={'Code': str})
        df['ListingDate'] = pd.to_datetime(df['ListingDate'], errors='coerce')

        if self.market in ['KOSPI-DESC', 'KOSDAQ-DESC', 'KONEX-DESC']:
            df = df[df['Market'] == self.market.replace('-DESC', '')].reset_index(drop=True)

        df.attrs = {'exchange':'KRX', 'source':'KRX', 'data':'LISTINGS'}
        return df

    
class KrxStockListing: # descriptive information
    def __init__(self, market):
        self.market = market
        self.headers = {
            'User-Agent': 'Chrome/78.0.3904.87 Safari/537.36',
            'Referer': 'https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd'
            }

    def read(self):
        # KRX 상장회사목록
        # For MacOS, SSL CERTIFICATION VERIFICATION ERROR
        ssl._create_default_https_context = ssl._create_unverified_context
        
        mkt_list = ['KRX-DESC', 'KOSPI-DESC', 'KOSDAQ-DESC', 'KONEX-DESC']
        if self.market not in mkt_list:
            raise ValueError(f"market shoud be one of {mkt_list}")
        
        url = 'http://kind.krx.co.kr/corpgeneral/corpList.do?method=download&searchType=13'
        r = requests.get(url, headers=self.headers)
        dfs = pd.read_html(io.StringIO(r.text), header=0)
        df_listing = dfs[0]
        cols_ren = {'회사명':'Name', '종목코드':'Code', '업종':'Sector', '주요제품':'Industry', 
                            '상장일':'ListingDate', '결산월':'SettleMonth',  '대표자명':'Representative', 
                            '홈페이지':'HomePage', '지역':'Region', }
        df_listing = df_listing.rename(columns = cols_ren)
        df_listing['Code'] = df_listing['Code'].str.zfill(6)
        df_listing['ListingDate'] = pd.to_datetime(df_listing['ListingDate'])

        # KRX 주식종목검색
        data = {'bld': 'dbms/comm/finder/finder_stkisu',}
        url = 'http://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd'
        r = requests.post(url, data, headers=self.headers)
        jo = json.loads(r.text)
        df_finder = pd.DataFrame(jo['block1'])
        
        # full_code, short_code, codeName, marketCode, marketName, marketEngName, ord1, ord2
        df_finder = df_finder.rename(columns={
                        'full_code': 'FullCode',
                        'short_code': 'Code',
                        'codeName': 'Name',
                        'marketCode': 'MarketCode',
                        'marketName': 'MarketName',
                        'marketEngName': 'Market',
                        'ord1': 'Ord1',
                        'ord2': 'Ord2',
                    })

        # 상장회사목록, 주식종목검색 병합
        df_left = df_finder[['Code', 'Name', 'Market']]
        df_right = df_listing[['Code', 'Sector', 'Industry', 'ListingDate', 'SettleMonth', 'Representative', 'HomePage', 'Region']]

        merged = pd.merge(df_left, df_right, how='left', left_on='Code', right_on='Code')
        if self.market in ['KONEX-DESC', 'KOSDAQ-DESC', 'KOSPI-DESC']:
            merged = merged[merged['Market']==self.market.replace('-DESC','')].reset_index(drop=True)
        merged.attrs = {'exchange':'KRX', 'source':'KRX', 'data':'LISTINGS'}
        merged = merged.drop_duplicates(subset='Code').reset_index(drop=True)
        return merged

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
    _krx_headers = {
        'User-Agent': 'Chrome/78.0.3904.87 Safari/537.36',
        'Referer': 'https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd'
    }
    url = 'http://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd'

    r = requests.post(url, data, headers=_krx_headers)
    try:
        jo = r.json()
    except:
        msg = r.text
        raise ValueError(msg)

    df = pd.DataFrame(jo['output'])
    col_map = {'ISU_CD':'Symbol', 'ISU_NM':'Name', 'MKT_NM':'Market', 
                'SECUGRP_NM':'SecuGroup', 'KIND_STKCERT_TP_NM':'Kind',
                'LIST_DD': 'ListingDate', 'DELIST_DD':'DelistingDate', 'DELIST_RSN_DSC':'Reason', 
                'ARRANTRD_MKTACT_ENFORCE_DD':'ArrantEnforceDate', 'ARRANTRD_END_DD':'ArrantEndDate', 
                'IDX_IND_NM':'Industry', 'PARVAL':'ParValue', 'LIST_SHRS':'ListingShares', 
                'TO_ISU_SRT_CD':'ToSymbol', 'TO_ISU_ABBRV':'ToName' }

    df = df.rename(columns=col_map)
    if len(df):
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
        return df
    return df[(from_date <= df['DelistingDate']) & (df['DelistingDate'] <= to_date)]

class KrxDelistingCache:
    def __init__(self, market, start=None, end=None):
        self.market = market
        self.headers = {
            'User-Agent': 'Chrome/78.0.3904.87 Safari/537.36',
            'Referer': 'https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd'
            }
        
        self.start = datetime(1960,1,1) if start==None else pd.to_datetime(start)
        self.start = datetime(1960,1,1) if self.start < datetime(1960,1,1) else self.start
        self.end = datetime.today() if end==None else pd.to_datetime(end)
        
    def read(self):
        url = 'http://data.krx.co.kr/comm/bldAttendant/executeForResourceBundle.cmd?baseName=krx.mdc.i18n.component&key=B128.bld'
        try:
            r = requests.get(url, headers=self.headers, timeout=5)
            j = json.loads(r.text)
        except:
            print(r.text)
            raise ValueError(f"Failed to load data from {url}")
        
        date_str = j['result']['output'][0]['max_work_dt']
        from datetime import datetime
        formatted_date = datetime.strptime(date_str, '%Y%m%d').strftime('%Y-%m-%d')
        
        csv_url = f'https://raw.githubusercontent.com/FinanceData/fdr_krx_data_cache/refs/heads/master/data/listing/delisting/{formatted_date}.csv'
        
        try:
            df = _read_cache_csv(csv_url, dtype={'Symbol': str, 'ToSymbol': str})
        except Exception as e:
            df = pd.DataFrame()
        
        if len(df) > 0:
            df['ListingDate'] = pd.to_datetime(df['ListingDate'], format='%Y-%m-%d', errors='coerce')
            df['DelistingDate'] = pd.to_datetime(df['DelistingDate'], format='%Y-%m-%d', errors='coerce')
            df['ArrantEnforceDate'] = pd.to_datetime(df['ArrantEnforceDate'], format='%Y-%m-%d', errors='coerce')
            df['ArrantEndDate'] = pd.to_datetime(df['ArrantEndDate'], format='%Y-%m-%d', errors='coerce')
            
            non_numeric_cols = [c for c in df.columns if df[c].dtype == object and c not in ['Symbol', 'Name', 'Market', 'SecuGroup', 'Kind', 'Reason', 'Industry', 'ToSymbol', 'ToName']]
            for col in non_numeric_cols:
                if col in ['ParValue', 'ListingShares']:
                    df[col] = pd.to_numeric(df[col].astype(str).str.replace(',', ''), errors='coerce')
            
            df = df[(self.start <= df['DelistingDate']) & (df['DelistingDate'] <= self.end)]
            df = df.reset_index(drop=True)

        df.attrs = {'exchange':'KRX', 'source':'KRX', 'data':'LISTINGS'}
        return df

class KrxDelisting:
    def __init__(self, market, start=None, end=None):
        self.market = market
        self.headers = {
            'User-Agent': 'Chrome/78.0.3904.87 Safari/537.36',
            'Referer': 'https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd'
            }
        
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
        self.headers = {
            'User-Agent': 'Chrome/78.0.3904.87 Safari/537.36',
            'Referer': 'http://data.krx.co.kr/'
            }
        
    def read(self):
        url = "http://kind.krx.co.kr/investwarn/adminissue.do?method=searchAdminIssueSub&currentPageSize=5000&forward=adminissue_down"
        r = requests.get(url,headers=self.headers)
        df = pd.read_html(io.StringIO(r.text), header=0, encoding='euc-kr')[0]
        df['지정일'] = pd.to_datetime(df['지정일'])
        col_map = {'종목코드':'Symbol', '종목명':'Name', '지정일':'DesignationDate', '지정사유':'Reason'}
        df.rename(columns=col_map, inplace=True)    
        df.attrs = {'exchange':'KRX', 'source':'KRX', 'data':'LISTINGS'}
        return df[['Symbol', 'Name', 'DesignationDate', 'Reason']]    
