# FinanceDataReader
# 2018-2024 [FinanceData.KR](https://financedata.github.io/) Open Source Financial data reader

import re
import requests
import pandas as pd
import calendar
from datetime import timedelta
from FinanceDataReader._utils import (_convert_letter_to_num, _validate_dates)

# 통화 코드 (ISO 4217, 귀금속과 역외 위안화 CNH 포함)
_CURRENCIES = set('''
    AED AFN ALL AMD ANG AOA ARS AUD AWG AZN BAM BBD BDT BGN BHD BIF BMD BND BOB BRL BSD BTN BWP BYN BZD
    CAD CDF CHF CLP CNH CNY COP CRC CUP CVE CZK DJF DKK DOP DZD EGP ERN ETB EUR FJD FKP GBP GEL GHS GIP GMD GNF GTQ GYD
    HKD HNL HTG HUF IDR ILS INR IQD IRR ISK JMD JOD JPY KES KGS KHR KMF KPW KRW KWD KYD KZT LAK LBP LKR LRD LSL LYD
    MAD MDL MGA MKD MMK MNT MOP MRU MUR MVR MWK MXN MYR MZN NAD NGN NIO NOK NPR NZD OMR PAB PEN PGK PHP PKR PLN PYG
    QAR RON RSD RUB RWF SAR SBD SCR SDG SEK SGD SHP SLE SOS SRD SSP STN SVC SYP SZL THB TJS TMT TND TOP TRY TTD TWD TZS
    UAH UGX USD UYU UZS VES VND VUV WST XAF XCD XOF XPF YER ZAR ZMW XAU XAG XPT XPD
'''.split())

def _map_symbol(symbol, exchange):
    '''
    'A/B' 형식의 심볼을 Yahoo 심볼로 바꿉니다. 그 밖의 심볼('BTC-USD', 'AAPL')은 그대로 둡니다
    * A 가 통화이면 환율: 'USD/KRW' -> 'KRW=X', 'GBP/USD' -> 'GBPUSD=X'
    * 아니면 코인: 'BTC/USD' -> 'BTC-USD'
    통화와 코드가 같은 코인은 Yahoo 심볼로 조회합니다 ('MNT-USD')
    '''
    m = re.fullmatch(r'([A-Z0-9]+)/([A-Z0-9]+)', symbol)
    if m:
        base, quote = m.groups()
        if base == 'USD':
            symbol = f'{quote}=X'
        elif base in _CURRENCIES:
            symbol = f'{base}{quote}=X'
        else:
            symbol = f'{base}-{quote}'

    symbol += '.T' if exchange=='TSE' else ''
    symbol += '.SZ' if exchange=='SZSE' else ''
    symbol += '.SS' if exchange=='SSE' else ''
    symbol += '.HK' if exchange=='HKEX' else ''
    symbol += '.VN' if exchange=='HOSE' else ''
    return symbol

def _yahoo_period(start, end):
    '''
    Yahoo chart API 의 period1/period2 (UTC 초)를 만듭니다.
    period2 는 미포함이고 일봉 시각은 거래소 개장 시각이라, 날짜 경계로 자르면
    종료일 봉이 빠지거나(시간대에 따라) 시작일 봉이 빠집니다.
    앞뒤로 넉넉히 요청한 뒤 날짜로 다시 자릅니다 (_yahoo_data_reader).
    '''
    start_day = pd.Timestamp(start).normalize()
    end_day = pd.Timestamp(end).normalize()
    period1 = calendar.timegm((start_day - timedelta(days=1)).timetuple())
    period2 = calendar.timegm((end_day + timedelta(days=2)).timetuple())
    return period1, period2

def _yahoo_chart(symbol, exchange, start, end):
    start_ts, end_ts = _yahoo_period(start, end)

    url = (
        f'https://query2.finance.yahoo.com/v8/finance/chart/{_map_symbol(symbol, exchange)}?'
        f'period1={start_ts}&period2={end_ts}&interval=1d&includeAdjustedClose=true'
    )
    r = requests.get(url, headers={'user-agent': 'Mozilla/5.0 AppleWebKit/537.36'})
    r.raise_for_status()
    jo = r.json()

    col_map = {'open':'Open', 'high':'High', 'low':'Low', 'close':'Close', 'volume':'Volume', 'adjclose':'Adj Close'}
    result = jo['chart']['result'][0]
    if not result.get('timestamp'): # 기간 내 데이터 없음
        return pd.DataFrame(columns=list(col_map.values()), index=pd.DatetimeIndex([], name='Date'), dtype=float)

    # Sydney's opening bar, for example, can fall on the previous UTC day.
    index = pd.to_datetime(result['timestamp'], unit='s', utc=True)
    exchange_tz = (result.get('meta') or {}).get('exchangeTimezoneName')
    if exchange_tz:
        try:
            index = index.tz_convert(exchange_tz)
        except (KeyError, ValueError):
            # Preserve the UTC date if the exchange timezone is unavailable.
            pass
    index = index.tz_localize(None).normalize()
    values  = {**result['indicators']['quote'][0], **result['indicators'].get('adjclose', [{}])[0]}
    df = pd.DataFrame(data=values, index=index)
    df = df.reindex(columns=list(col_map.keys()))
    # 시작일·종료일 모두 포함 (KRX·Naver 리더와 동일)
    df = df[(df.index >= pd.Timestamp(start).normalize()) & (df.index <= pd.Timestamp(end).normalize())]
    df = df.rename(columns=col_map) # columns rename
    df = df[col_map.values()] # columns reorder
    # Ignore a blank quote only when the same day has a quote with data.
    has_data = df.notna().any(axis=1).to_numpy()
    df = df[has_data | ~df.index.isin(df.index[has_data])]
    # Keep the final remaining row for each daily bar.
    df = df[~df.index.duplicated(keep='last')]
    return df

def _fx_pair(symbol):
    '''
    'CNY/KRW' 같은 통화쌍이면 ('CNY', 'KRW'), 아니거나 USD 로 시작하면 None
    '''
    base, _, quote = symbol.partition('/')
    if base in _CURRENCIES and quote in _CURRENCIES and base != quote and base != 'USD':
        return base, quote
    return None

def _invert_fx(df):
    '''
    역방향 환율(예: KRW/CNY)을 뒤집어 원래 통화쌍(CNY/KRW) 가격으로 만듭니다.
    '''
    return pd.DataFrame({
        'Open': 1 / df['Open'],
        'High': 1 / df['Low'],
        'Low': 1 / df['High'],
        'Close': 1 / df['Close'],
        'Volume': df['Volume'],
        'Adj Close': 1 / df['Adj Close'],
    }, index=df.index)

def _yahoo_data_reader(symbol, exchange, start, end):
    df = _yahoo_chart(symbol, exchange, start, end)

    # Yahoo 에 일부 통화쌍(예: CNYKRW=X)은 과거 데이터가 없고 당일 시세만 있습니다.
    # 이런 경우 역방향 통화쌍(KRWCNY=X)을 받아 뒤집어서 반환합니다.
    pair = _fx_pair(symbol)
    if pair and len(df) <= 1 and (pd.Timestamp(end) - pd.Timestamp(start)).days >= 7:
        inv = _yahoo_chart(f'{pair[1]}/{pair[0]}', exchange, start, end)
        if len(inv) > len(df):
            df = _invert_fx(inv)
    return df
    
class YahooDailyReader:
    def __init__(self, symbol, start=None, end=None, exchange=None):
        start, end = _validate_dates(start, end)
        self.start = start
        self.end = end
        self.symbol = symbol.upper()
        self.exchange = exchange.upper() if exchange else ''

    def read(self):
        # single symbol
        if ',' not in self.symbol: 
            return _yahoo_data_reader(self.symbol, self.exchange, self.start, self.end)

        # multiple symbols, merge close price data as columns
        df_list = []
        sym_list = [s.strip() for s in self.symbol.split(',') if s]
        for sym in sym_list:
            df = _yahoo_data_reader(sym, self.exchange, self.start, self.end)
            df = df[['Adj Close']]
            df = df.rename(columns={'Adj Close':sym})
            df_list.append(df)
        merged = pd.concat(df_list, axis=1)
        merged.attrs = {'exchange':self.exchange, 'source':'YAHOO', 'data':'PRICE'}
        return merged
    