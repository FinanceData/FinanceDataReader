import re
import requests
import pandas as pd
from io import StringIO
from FinanceDataReader._utils import (_convert_letter_to_num, _validate_dates)

def _naver_data_reader(symbol, start, end):
    url = 'https://fchart.stock.naver.com/sise.nhn?timeframe=day&count=6000&requestType=0&symbol='
    r = requests.get(url + symbol)

    data_list = re.findall(r'<item data=\"(.*?)\" />', r.text, re.DOTALL)
    if len(data_list) == 0:
        print(f'"{symbol}" invalid symbol or has no data')
        return pd.DataFrame()
    data = '\n'.join(data_list)
    df = pd.read_csv(StringIO(data), delimiter='|', header=None, dtype={0:str})
    df.columns  = ['Date', 'Open', 'High', 'Low', 'Close', 'Volume']
    df['Date'] = pd.to_datetime(df['Date'], format='%Y%m%d')
    df.set_index('Date', inplace=True)
    df.sort_index(inplace=True)
    df['Change'] = df['Close'].pct_change()
    return df.loc[start:end]

class NaverDailyReader:
    def __init__(self, symbol, start=None, end=None):
        self.symbol = symbol
        self.source, self.code = symbol.split(':') if ':' in symbol else (None, symbol)
        self.start, self.end = _validate_dates(start, end)

    def read(self):
        # single code
        if ',' not in self.code: 
            return _naver_data_reader(self.code, self.start, self.end)
        
        # multiple codes, merge close price data as columns
        code_list = [s.strip() for s in self.code.split(',') if s]
        df_list = []
        for sym in code_list:
            try:
                df = _naver_data_reader(sym, self.start, self.end)
            except Exception as e:
                print(e, f' - "{sym}" not found or invalid periods')
            df_list.append(df.loc[self.start:self.end])
        merged = pd.concat([x['Close'] for x in df_list], axis=1)
        merged.columns = code_list
        merged.attrs = {'exchange':'KRX', 'source':'NAVER', 'data':'PRICE'}
        return merged


# 국채 수익률 (Reuters 코드: 'KR10YT=RR', 'US10YT=RR' ...)
BOND_SYMBOL_RE = re.compile(r'^[A-Z]{2}\d{1,2}[MY]T=RR$')
_BOND_URL = 'https://api.stock.naver.com/marketindex/bond/{}/prices'
_BOND_PAGE_SIZE = 60 # API 최대값
_HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36'}

def is_bond_symbol(codes):
    '''
    'KR10YT=RR' 또는 'KR1YT=RR,KR10YT=RR' 처럼 모두 국채 수익률 심볼이면 True
    '''
    code_list = [s for s in codes.split(',') if s]
    return bool(code_list) and all(BOND_SYMBOL_RE.match(s) for s in code_list)

def _naver_bond_reader(symbol, start, end):
    '''
    네이버 증권 채권 금리 일별 시세 (최근 약 3년)
    '''
    start, end = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    rows = []
    for page in range(1, 1000):
        r = requests.get(_BOND_URL.format(symbol), params={'page': page, 'pageSize': _BOND_PAGE_SIZE}, headers=_HEADERS)
        r.raise_for_status()
        items = r.json() if r.text.strip() else []
        if not items:
            break
        rows += items
        if pd.Timestamp(items[-1]['localTradedAt'][:10]) < start or len(items) < _BOND_PAGE_SIZE:
            break

    columns = ['Open', 'High', 'Low', 'Close', 'Change']
    if not rows:
        print(f'"{symbol}" invalid symbol or has no data')
        return pd.DataFrame(columns=columns, index=pd.DatetimeIndex([], name='Date'), dtype=float)

    df = pd.DataFrame(rows)
    df = pd.DataFrame({
        'Date': pd.to_datetime(df['localTradedAt'].str[:10]),
        'Open': pd.to_numeric(df['openPrice'], errors='coerce'),
        'High': pd.to_numeric(df['highPrice'], errors='coerce'),
        'Low': pd.to_numeric(df['lowPrice'], errors='coerce'),
        'Close': pd.to_numeric(df['closePrice'], errors='coerce'),
        'Change': pd.to_numeric(df['fluctuationsRatio'], errors='coerce') / 100,
    })
    df = df.drop_duplicates('Date').set_index('Date').sort_index()
    return df[(df.index >= start) & (df.index <= end)]

class NaverBondReader:
    '''
    국채 수익률 ('KR1YT=RR', 'KR10YT=RR', 'US10YT=RR' ...)
    '''
    def __init__(self, symbol, start=None, end=None):
        self.code = symbol.split(':')[-1]
        self.start, self.end = _validate_dates(start, end)

    def read(self):
        code_list = [s.strip() for s in self.code.split(',') if s]
        if len(code_list) == 1:
            return _naver_bond_reader(code_list[0], self.start, self.end)

        # multiple codes, merge close price data as columns
        merged = pd.concat([_naver_bond_reader(c, self.start, self.end)['Close'] for c in code_list], axis=1)
        merged.columns = code_list
        merged.attrs = {'source':'NAVER', 'data':'BOND'}
        return merged
