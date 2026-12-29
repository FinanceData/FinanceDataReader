import re
import requests
import pandas as pd
from io import StringIO
from FinanceDataReader._utils import (_convert_letter_to_num, _validate_dates)

_HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36'}

# 종목/ETF 일별 시세 (기간 지정, 상장일부터 전체 제공)
_CHART_URL = 'https://api.stock.naver.com/chart/domestic/item/{}/day'
_CHART_COLUMNS = {
    'localDate': 'Date', 'openPrice': 'Open', 'highPrice': 'High', 'lowPrice': 'Low',
    'closePrice': 'Close', 'accumulatedTradingVolume': 'Volume',
}
# 네이버 일봉은 대부분의 종목에서 1990-03-02 부터 수정주가다. 그 이전(1990-01-03 ~ 1990-02-28)은
# 여러 종목에서 수정되지 않은 가격이라(삼성전자 43,500 -> 423) 버린다
_ADJUSTED_SINCE = '19900301'
# 종목코드 ('005930', '0001A0'). 'KOSPI', 'KPI200' 같은 지수 심볼은 해당하지 않는다
_STOCK_CODE_RE = re.compile(r'^\d[0-9A-Z]{5}$')

def _naver_chart_rows(symbol, start, end):
    # 시작일의 Change 를 전일 종가로 계산할 수 있게 30일 앞에서부터 받는다
    params = {
        'startDateTime': (pd.Timestamp(start) - pd.Timedelta(days=30)).strftime('%Y%m%d0000'),
        'endDateTime': pd.Timestamp(end).strftime('%Y%m%d0000'),
    }
    r = requests.get(_CHART_URL.format(symbol), params=params, headers=_HEADERS)
    r.raise_for_status()
    items = r.json()
    if not items:
        return pd.DataFrame()
    df = pd.DataFrame(items)[list(_CHART_COLUMNS)].rename(columns=_CHART_COLUMNS)
    df = df[df['Date'].astype(str) >= _ADJUSTED_SINCE].copy()
    if df.empty:
        return pd.DataFrame()
    df[['Open', 'High', 'Low', 'Close', 'Volume']] = df[['Open', 'High', 'Low', 'Close', 'Volume']].astype('int64')
    return df

def _naver_fchart_rows(symbol):
    # 지수 등 종목코드가 아닌 심볼. 최근 3,000 거래일까지만 제공된다
    url = 'https://fchart.stock.naver.com/sise.nhn?timeframe=day&count=6000&requestType=0&symbol='
    r = requests.get(url + symbol)

    data_list = re.findall(r'<item data=\"(.*?)\" />', r.text, re.DOTALL)
    if len(data_list) == 0:
        return pd.DataFrame()
    data = '\n'.join(data_list)
    df = pd.read_csv(StringIO(data), delimiter='|', header=None, dtype={0:str})
    df.columns  = ['Date', 'Open', 'High', 'Low', 'Close', 'Volume']
    return df

def _naver_data_reader(symbol, start, end):
    if _STOCK_CODE_RE.match(symbol):
        df = _naver_chart_rows(symbol, start, end)
    else:
        df = _naver_fchart_rows(symbol)
    if len(df) == 0:
        print(f'"{symbol}" invalid symbol or has no data')
        columns = ['Open', 'High', 'Low', 'Close', 'Volume', 'Change']
        return pd.DataFrame(columns=columns, index=pd.DatetimeIndex([], name='Date'))
    df['Date'] = pd.to_datetime(df['Date'], format='%Y%m%d')
    df = df.set_index('Date')
    df = df.sort_index()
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
                df = pd.DataFrame(columns=['Close'], index=pd.DatetimeIndex([], name='Date'))
            df_list.append(df.loc[self.start:self.end])
        merged = pd.concat([x['Close'] for x in df_list], axis=1)
        merged.columns = code_list
        merged.attrs = {'exchange':'KRX', 'source':'NAVER', 'data':'PRICE'}
        return merged


# 국채 수익률 (Reuters 코드: 'KR10YT=RR', 'US10YT=RR' ...)
BOND_SYMBOL_RE = re.compile(r'^[A-Z]{2}\d{1,2}[MY]T=RR$')
_MARKETINDEX_URL = 'https://api.stock.naver.com/marketindex/{}/{}/prices'
_BOND_PAGE_SIZE = 60 # API 최대값

def is_bond_symbol(codes):
    '''
    'KR10YT=RR' 또는 'KR1YT=RR,KR10YT=RR' 처럼 모두 국채 수익률 심볼이면 True
    '''
    code_list = [s for s in codes.split(',') if s]
    return bool(code_list) and all(BOND_SYMBOL_RE.match(s) for s in code_list)

# 네이버 marketindex 시세 (심볼 -> (카테고리, 네이버 코드)), 종가만 제공
MARKETINDEX_SYMBOL_MAP = {
    'M04020000': ('metals', 'M04020000'), # 국내 금 (원/g, 2014-03-24~)
    'OIL_GSL': ('energy', 'OIL_GSL'), # 국내 휘발유 평균가 (원/L, 2008-04-15~)
    'OIL_LO': ('energy', 'OIL_LO'), # 국내 경유 평균가 (원/L, 2008-04-15~)
}
# KRX 금시장 상품코드 -> 네이버 심볼
KRX_MARKETINDEX_SYMBOL_MAP = {
    '04020000': 'M04020000', # KRX 금 99.99% 1Kg (원/g)
}

def is_marketindex_symbol(codes, source):
    '''
    'KRX:04020000', 'NAVER:M04020000', 'NAVER:OIL_GSL' 처럼 네이버 marketindex 심볼이면 True
    '''
    symbol_map = {'KRX': KRX_MARKETINDEX_SYMBOL_MAP, 'NAVER': MARKETINDEX_SYMBOL_MAP}.get(source, {})
    code_list = [s for s in codes.split(',') if s]
    return bool(code_list) and all(s in symbol_map for s in code_list)

def _to_num(s):
    return pd.to_numeric(s.astype(str).str.replace(',', ''), errors='coerce')

def _naver_marketindex_reader(category, symbol, start, end):
    '''
    네이버 증권 marketindex 일별 시세 (category: 'bond', 'metals')
    '''
    start, end = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    rows = []
    for page in range(1, 1000):
        r = requests.get(_MARKETINDEX_URL.format(category, symbol), params={'page': page, 'pageSize': _BOND_PAGE_SIZE}, headers=_HEADERS)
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
        'Open': _to_num(df['openPrice']),
        'High': _to_num(df['highPrice']),
        'Low': _to_num(df['lowPrice']),
        'Close': _to_num(df['closePrice']),
        'Change': _to_num(df['fluctuationsRatio']) / 100,
    })
    # 금 시세처럼 시가/고가/저가를 제공하지 않으면 0으로 내려온다
    for col in ['Open', 'High', 'Low']:
        df[col] = df[col].mask(df[col] == 0)
    df = df.drop_duplicates('Date').set_index('Date').sort_index()
    return df[(df.index >= start) & (df.index <= end)]

def _naver_bond_reader(symbol, start, end):
    '''
    네이버 증권 채권 금리 일별 시세 (최근 약 3년)
    '''
    return _naver_marketindex_reader('bond', symbol, start, end)

def _naver_symbol_reader(symbol, start, end):
    '''
    네이버 증권 marketindex 일별 시세 (국내 금, 휘발유, 경유)
    '''
    symbol = KRX_MARKETINDEX_SYMBOL_MAP.get(symbol, symbol)
    category, code = MARKETINDEX_SYMBOL_MAP[symbol]
    return _naver_marketindex_reader(category, code, start, end)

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

class NaverMarketIndexReader:
    '''
    국내 금 원/g ('KRX:04020000', 'NAVER:M04020000')
    국내 휘발유, 경유 평균가 원/L ('NAVER:OIL_GSL', 'NAVER:OIL_LO')
    '''
    def __init__(self, symbol, start=None, end=None):
        self.code = symbol.split(':')[-1]
        self.start, self.end = _validate_dates(start, end)

    def read(self):
        code_list = [s.strip() for s in self.code.split(',') if s]
        if len(code_list) == 1:
            df = _naver_symbol_reader(code_list[0], self.start, self.end)
            df.attrs = {'source':'NAVER', 'data':'MARKETINDEX'}
            return df

        # multiple codes, merge close price data as columns
        merged = pd.concat([_naver_symbol_reader(c, self.start, self.end)['Close'] for c in code_list], axis=1)
        merged.columns = code_list
        merged.attrs = {'source':'NAVER', 'data':'MARKETINDEX'}
        return merged
