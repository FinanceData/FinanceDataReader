# KRX scaper for FinanceDataReader  
# 2023 FinacneData.KR

import pandas as pd
from FinanceDataReader.krx._http import krx_json, krx_last_trading_date

def _krx_index_codes():
    '''
    [11006] 지수목록 조회
    '''
    form_data = {
        'locale': 'ko_KR',
        'mktsel': '1',
        'searchText':'',
        'bld': 'dbms/comm/finder/finder_equidx',
    }
    krx_index = pd.DataFrame(krx_json(form_data)['block1'])
    krx_index = krx_index.sort_values(['full_code','short_code'])
    krx_index = krx_index.reset_index(drop=True)
    return krx_index

def _krx_index_listings(idx1, idx2, date=None):
    '''
    [11006] 지수구성종목: 해당지수 항목의 구성종목 데이터
    * idx1= full (index_codes 참고)
    * idx2='013' (index_codes 참고)
    * date: 날짜 (기본값 가장 최근 거래일)
    '''
    end = krx_last_trading_date(date)
    form_data = {
        'bld': 'dbms/MDC/STAT/standard/MDCSTAT00601',
        'indIdx': idx1,
        'indIdx2': idx2,
        'param1indIdx_finder_equidx0_1': '',
        'trdDd': end.strftime('%Y%m%d'),
        'money': '1',
        'csvxls_isNo': 'false',
    }
    df = pd.DataFrame(krx_json(form_data)['output'])

    cols_map = {'ISU_SRT_CD':'Code', 'ISU_ABBRV':'Name',
                'TDD_CLSPRC':'Close', 'FLUC_TP_CD':'RateCode',
                'CMPPREVDD_PRC':'ComparedRate', 'FLUC_RT':'Rate',
                'MKTCAP':'Marcap'}

    if not len(df):
        print('No data found')
        return pd.DataFrame({}, columns=cols_map.values())

    df = df.replace(r',', '', regex=True)
    df = df.mask(df == '')
    numeric_cols = ['TDD_CLSPRC', 'STR_CMP_PRC', 'FLUC_RT', 'MKTCAP']
    df[numeric_cols] = df[numeric_cols].apply(pd.to_numeric, errors='coerce')

    df = df.rename(columns=cols_map)
    return df

class KrxSnapReader:
    def __init__(self, ticker):
        self.ticker = ticker

    def read(self):
        if self.ticker == 'KRX/INDEX/LIST': # 지수목록
            df = _krx_index_codes()
            df['Code'] = df['full_code'] + df['short_code']
            df = df.rename(columns={'codeName':'Name', 'marketName':'Market'})
            return df[['Code', 'Name', 'Market']]
        elif self.ticker.startswith('KRX/INDEX/STOCK/'): # 지수구성종목
            code = self.ticker.split('/')[-1]
            df = _krx_index_listings(code[0], code[1:])
            return df
        else:
            raise NotImplementedError(f'"{self.ticker}" is not implemented')
            
