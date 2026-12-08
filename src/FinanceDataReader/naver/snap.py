#-*- coding: utf-8 -*-
# (c) 2018~2024 FinaceData.KR

import re
import io
import json
import pandas as pd
import requests
from bs4 import BeautifulSoup
from io import StringIO
from datetime import datetime
from tqdm import tqdm

# navercomp.wisereport.co.kr (재무제표·투자지표·유동비율) 는 브라우저 User-Agent 가 없는 요청의 연결을 끊습니다 (#294)
_WISEREPORT_HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36'}

# 새 네이버증권(stock.naver.com) 시가총액 순위 API 필드 -> 기존 컬럼, 단위 나눗수
_MARCAP_COLUMNS = [
    # 컬럼, (구역, 필드), 나눗수
    ('현재가', ('krx', 'currentPrice'), 1),
    ('전일비', ('krx', 'changePrice'), 1),
    ('등락률', ('krx', 'changeRate'), 100),
    ('액면가', None, 1),
    ('거래량', ('krx', 'tradingVolume'), 1),
    ('시가', ('krx', 'openingPrice'), 1),
    ('고가', ('krx', 'highPrice'), 1),
    ('저가', ('krx', 'lowPrice'), 1),
    ('매수호가', ('krx', 'bidPrice'), 1),
    ('매도호가', ('krx', 'askPrice'), 1),
    ('매수총잔량', ('krx', 'bidVolume'), 1),
    ('매도총잔량', ('krx', 'askVolume'), 1),
    ('거래대금', ('krx', 'tradingValue'), 1e6), # 백만원
    ('전일거래량', (None, 'prevTradingVolume'), 1),
    ('외국인비율', (None, 'foreignHoldRatio'), 1),
    ('상장주식수', (None, 'listedStockCount'), 1e3), # 천주
    ('시가총액', ('krx', 'marketCap'), 1e8), # 억원
    ('자산총계', (None, 'totalAssets'), 1e8),
    ('부채총계', (None, 'totalLiabilities'), 1e8),
    ('매출액', (None, 'sales'), 1e8),
    ('매출액증가율', (None, 'salesIncreaseRate'), 1),
    ('영업이익', (None, 'operatingProfit'), 1e8),
    ('영업이익증가율', (None, 'operatingProfitIncreaseRate'), 1),
    ('당기순이익', (None, 'netIncome'), 1e8),
    ('주당순이익', (None, 'eps'), 1),
    ('보통주배당금', (None, 'dividendAmount'), 1),
    ('PER', (None, 'per'), 1),
    ('ROE', (None, 'roe'), 100),
    ('ROA', (None, 'roa'), 100),
    ('PBR', (None, 'pbr'), 1),
    ('유보율', (None, 'reserveRatio'), 100),
]

def marcap(market='KRX', verbose=1):
    '''
    시가총액순 종목 데이터를 반환합니다.
    * market: 'KOSPI'=코스피, 'KOSDAQ'=코스닥, 'KRX'=코스피+코스닥
    * verbose: 1=진행상태를 표시합니다

    단위: 거래대금=백만원, 상장주식수=천주, 시가총액·자산총계·부채총계·매출액·영업이익·당기순이익=억원
    등락률·ROE·ROA·유보율은 비율(1%=0.01), 전일비는 하락이면 음수입니다.
    액면가는 새 네이버증권에서 제공하지 않아 값이 비어 있습니다.
    '''
    market = market.strip().upper()
    if market not in ('KOSPI', 'KOSDAQ', 'KRX'):
        raise ValueError("market must be one of 'KOSPI', 'KOSDAQ' or 'KRX'")

    url = 'https://stock.naver.com/api/domestic/market/stock/ranking'
    headers = {'User-Agent':'Mozilla/5.0 AppleWebKit/537.36 Edg/122.0.0.0'}
    params = {'exchangeType': 'krx', 'listingType': 'marketCapDesc', 'size': 100}
    if market != 'KRX':
        params['marketType'] = market

    items, index, progress = [], 0, None
    while True:
        r = requests.get(url, params={**params, 'index': index}, headers=headers)
        r.raise_for_status()
        j = r.json()
        items.extend(j.get('items') or [])
        if verbose and progress is None:
            progress = tqdm(total=-(-int(j.get('totalCount') or 0) // 100))
        if progress is not None:
            progress.update(1)
        if not j.get('hasNext') or not j.get('items'):
            break
        index += 1
    if progress is not None:
        progress.close()

    rows = []
    for item in items:
        row = {'종목코드': item.get('itemCode'), '종목명': item.get('itemName')}
        for col, src, div in _MARCAP_COLUMNS:
            if src is None:
                row[col] = None
                continue
            area, key = src
            value = (item.get(area) or {}).get(key) if area else item.get(key)
            value = pd.to_numeric(value, errors='coerce')
            row[col] = value / div if div != 1 else value
        rows.append(row)

    columns = ['N', '종목코드', '종목명'] + [col for col, _, _ in _MARCAP_COLUMNS]
    df = pd.DataFrame(rows, columns=columns[1:])
    df['액면가'] = pd.to_numeric(df['액면가'])
    df = df.sort_values('시가총액', ascending=False, kind='stable').reset_index(drop=True)
    df.insert(0, 'N', range(1, len(df) + 1))
    return df[columns]


def _num(x):
    '''숫자 문자열(콤마, 단위 포함)을 float 로 변환합니다. 값이 없으면 None'''
    if x is None:
        return None
    v = pd.to_numeric(re.sub(r'[,\s원주배%억]', '', str(x)), errors='coerce')
    return None if pd.isna(v) else float(v)


def _stock_naver_json(path):
    '''stock.naver.com 내부 API 를 호출해 JSON 을 반환합니다'''
    headers = {'User-Agent':'Mozilla/5.0 AppleWebKit/537.36 Edg/122.0.0.0'}
    r = requests.get('https://stock.naver.com' + path, headers=headers)
    r.raise_for_status()
    return r.json() or {}


def factors(code):
    '''
    다양한 팩터데이터(dict)를 반환합니다.
    * code: 종목코드

    반환값(dict): 반환값의 항목은 다음과 같습니다
    '회사개요', '시가총액'(억원), '상장주식수',
    '외국인한도주식수', '외국인보유주식수', '외국인소진율',
    '목표주가', '최고52주', '최저52주',
    'PER', 'EPS', '추정PER', '추정EPS', 'PBR', 'BPS', '배당수익률',
    '동일업종_PER', '동일업종_등락률',
    '자사주_보유지분', '자사주_주식수',

    * 외국인한도주식수: 외국인 보유 한도가 없는 종목은 상장주식수, 한도가 있는 종목은 None
    * PBR, BPS, 추정PER, 추정EPS, 동일업종_PER, 회사개요, 자사주: navercomp.wisereport.co.kr (전일 기준)
    * 가져오지 못한 항목은 None
    '''

    keys = [
        '회사개요', '시가총액', '상장주식수',
        '외국인한도주식수', '외국인보유주식수', '외국인소진율',
        '목표주가', '최고52주', '최저52주',
        'PER', 'EPS', '추정PER', '추정EPS', 'PBR', 'BPS', '배당수익률',
        '동일업종_PER', '동일업종_등락률',
        '자사주_보유지분', '자사주_주식수',
    ]
    factor_data = dict.fromkeys(keys)

    # 시세·외국인·투자지표 (새 네이버증권 stock.naver.com)
    try:
        price = _stock_naver_json(f'/api/domestic/detail/{code}/price')
        snapshot = _stock_naver_json(f'/api/stockSecurity/items/v2/domestic/{code}/price-snapshot').get('krx') or {}

        market_cap = _num(price.get('marketSum'))
        factor_data['시가총액'] = None if market_cap is None else round(market_cap / 1e8) # 원 -> 억원
        factor_data['상장주식수'] = _num(price.get('listedStockCnt'))
        factor_data['외국인보유주식수'] = _num(price.get('frgnHoldCnt'))
        factor_data['외국인소진율'] = _num(snapshot.get('foreignExhaustionRatio'))
        hold_ratio = _num(snapshot.get('foreignHoldRatio'))
        if hold_ratio is not None and hold_ratio == factor_data['외국인소진율']: # 보유 한도 없음
            factor_data['외국인한도주식수'] = factor_data['상장주식수']
        factor_data['최고52주'] = _num(snapshot.get('highPriceOf52Weeks') or price.get('week52HighPrice'))
        factor_data['최저52주'] = _num(snapshot.get('lowPriceOf52Weeks') or price.get('week52LowPrice'))
        factor_data['PER'] = _num(price.get('per'))
        factor_data['EPS'] = _num(price.get('eps'))
        factor_data['배당수익률'] = _num(price.get('dividendRate'))
    except (requests.RequestException, ValueError, AttributeError) as e:
        print(code, e)

    # 목표주가 (컨센서스)
    try:
        consensus = _stock_naver_json(f'/api/stockSecurity/items/v2/domestic/{code}/consensus')
        factor_data['목표주가'] = _num(consensus.get('targetPriceMean'))
    except (requests.RequestException, ValueError) as e:
        print(code, e)

    # 동일업종 등락률
    try:
        industry_code = _stock_naver_json(f'/api/stockSecurity/items/v2/domestic/{code}/profile').get('industryCode')
        if industry_code:
            for sector in _stock_naver_items('/api/stockSecurity/rankings/v2/domestic/industries'):
                if sector.get('code') == industry_code:
                    factor_data['동일업종_등락률'] = _num(sector.get('changeRate'))
                    break
    except (requests.RequestException, ValueError) as e:
        print(code, e)

    # 회사개요, PBR·BPS, 추정PER·추정EPS, 업종PER, 자사주 (wisereport 기업현황)
    try:
        url = f'https://navercomp.wisereport.co.kr/v2/company/c1010001.aspx?cmp_cd={code}'
        html = requests.get(url, headers=_WISEREPORT_HEADERS).text
        soup = BeautifulSoup(html, 'lxml')

        comment = soup.select_one('.cmp_comment')
        if comment:
            factor_data['회사개요'] = comment.get_text(' ', strip=True)

        # 'EPS 31,809 BPS 92,903 PER 5.83 업종PER 4.84 PBR 2.00 현금배당수익률 0.90% 12월 결산'
        summary = ' '.join(td.get_text(' ', strip=True) for td in soup.select('td.cmp-table-cell'))
        for label, key in [('BPS', 'BPS'), ('PBR', 'PBR'), ('업종PER', '동일업종_PER')]:
            m = re.search(r'(?<![가-힣A-Za-z])' + label + r'\s+(-?[\d,.]+)', summary)
            if m:
                factor_data[key] = _num(m.group(1))

        dfs = pd.read_html(io.StringIO(html))
        for df in dfs:
            # 주요지표 표: 마지막 (E) 컬럼이 컨센서스 추정치
            if len(df.columns) and df.columns[0] == '주요지표' and str(df.columns[-1]).endswith('(E)'):
                est = df.set_index('주요지표').iloc[:, -1]
                factor_data['추정PER'] = _num(est.get('PER'))
                factor_data['추정EPS'] = _num(est.get('EPS'))
            if '주요주주' in df.columns:
                df = df.set_index('주요주주')
                자사주_주식수, 자사주_보유지분 = 0, 0
                if '자사주' in df.index:
                    자사주_주식수 = _num(df.loc['자사주', '보유주식수(보통)'])
                    자사주_보유지분 = _num(df.loc['자사주', '보유지분(%)'])
                factor_data['자사주_주식수'] = 자사주_주식수
                factor_data['자사주_보유지분'] = 자사주_보유지분
    except (requests.RequestException, ValueError) as e:
        print(code, e)

    return factor_data


def stock_price_day(code, start=None, end=None):
    '''
    기간(start ~ end)사이의 종목(code)의 일별 가격 데이터를 데이터프레임으로 반환합니다
    * code: 종목코드
    * start: 시작일(기본값: 1970-01-01)
    * end: 종료일(기본값: 오늘)

    네이버 차트 데이터는 최근 3,000 거래일(약 12년)까지만 제공됩니다.
    '''

    # 최신 pandas 에서는 pd.to_datetime(None) 이 None 이 아니라 NaT 를 반환하므로 변환 전에 기본값을 채웁니다
    start = pd.to_datetime(start) if start is not None else pd.Timestamp(1970, 1, 1)
    end = pd.to_datetime(end) if end is not None else pd.Timestamp.today()

    url = 'https://fchart.stock.naver.com/sise.nhn?timeframe=day&count=6000&requestType=0&symbol='
    r = requests.get(url + code)

    data_list = re.findall(r'<item data=\"(.*?)\" />', r.text, re.DOTALL)
    if len(data_list) == 0:
        return pd.DataFrame()
    data = '\n'.join(data_list)
    df = pd.read_csv(StringIO(data), delimiter='|', header=None, dtype={0:str})
    df.columns  = ['Date', 'Open', 'High', 'Low', 'Close', 'Volume']
    df['Date'] = pd.to_datetime(df['Date'], format='%Y%m%d')
    df = df.set_index('Date').sort_index()
    df['Change'] = df['Close'].pct_change()

    return df[(df.index >= start) & (df.index <= end)]


_MINUTE_COLUMNS = {
    # 새 네이버증권(stock.naver.com) 분봉 API 필드 -> 기존 컬럼
    'currentPrice': '체결가',
    'changePrice': '전일비',
    'askPrice': '매도',
    'bidPrice': '매수',
    'tradingVolume': '거래량',
    'executedVolume': '변동량',
    'tradingValue': '거래대금',
}

def stock_price_minute(code, date=None):
    '''
    지정한 날짜의 분봉 데이터를 데이터프레임으로 반환합니다 (최근 6영업일 정도까지 가능)
    * code: 종목코드
    * date: 날짜 (기본값: 오늘)

    거래량은 누적 거래량, 변동량은 해당 1분 동안의 거래량, 거래대금은 누적 거래대금(백만원)입니다.
    전일비는 하락이면 음수입니다. 정규장 이후 시간외 거래 시각도 포함됩니다.
    데이터가 없는 날(휴장일, 제공 기간 이전)은 빈 데이터프레임을 반환합니다.
    '''
    dt = datetime.today() if date is None else pd.to_datetime(date)
    url = f'https://stock.naver.com/api/stockSecurity/items/v2/domestic/{code}/intraday-prices/paged'
    headers = {'User-Agent':'Mozilla/5.0 AppleWebKit/537.36 Edg/122.0.0.0'}

    rows, index, base_traded_at = [], 0, None
    while True:
        params = {'tradedDate': dt.strftime('%Y-%m-%d'), 'size': 100, 'index': index}
        if base_traded_at:
            params['baseTradedAt'] = base_traded_at # 장중에도 같은 시점 기준으로 페이지를 넘김
        r = requests.get(url, params=params, headers=headers)
        r.raise_for_status()
        j = r.json()
        rows.extend(j.get('items') or [])
        base_traded_at = j.get('baseTradedAt')
        if not j.get('hasNext') or not j.get('items'):
            break
        index += 1

    df = pd.DataFrame(rows, columns=['localTradedAt', 'priceMovement', *_MINUTE_COLUMNS])
    df['체결시각'] = pd.to_datetime(df['localTradedAt'].str.slice(0, 19))
    for key, col in _MINUTE_COLUMNS.items():
        df[col] = pd.to_numeric(df[key]).astype('Int64')
    falling = df['priceMovement'].fillna('').str.lower().str.contains('fall|lower')
    df.loc[falling, '전일비'] = -df.loc[falling, '전일비']
    df = df[['체결시각', *_MINUTE_COLUMNS.values()]]
    df = df.drop_duplicates('체결시각').sort_values('체결시각').set_index('체결시각')
    return df


def finstate_detail(code, rpt='0', freq='0', gubun='MAIN'):
    '''
    네이버 파이낸스로 부터 상세재무제표를 읽어온다
    :param code: 종목코드: '005930'
    :param rpt: 종류: '0'=손익계산서(기본값), '1'=재무상태표, '2'=현금흐름표
    :param freq: 기간: '0'=연간(기본값), '1'=분기
    :param gubun: 구분: 'MAIN'=주재무제표(기본값), 'IFRSS'=KIFRS별도, 'IFRSL'=IFRS연결, 'GAAPS'=GAAP개별, 'GAAPL'=GAAP연결
    '''

    # encparam 가져오기
    url = 'https://navercomp.wisereport.co.kr/v2/company/c1010001.aspx?cmp_cd=005930'
    html_text = requests.get(url, headers=_WISEREPORT_HEADERS).text
    encparam = re.findall (r"encparam: '(.*?)'", html_text)[0]

    url = f'https://navercomp.wisereport.co.kr/v2/company/cF3002.aspx?cmp_cd={code}&frq={freq}&rpt={rpt}&finGubun={gubun}&frqTyp={freq}&cn=&encparam={encparam}'
    # 페이지 가져오기
    headers={**_WISEREPORT_HEADERS, 'Referer': url}
    r = requests.get(url, headers=headers)
    jo = json.loads(r.text)

    # DataFrame 생성
    df = pd.json_normalize(jo, 'DATA')

    # DATA1~DATA6 컬럼 이름 바꾸기
    jo_yymm = jo['YYMM'][:6]
    date_str_list = []
    for yymm in jo_yymm:
        m = re.search(r'(\d{4}/\d{0,2}).*', yymm)
        date_str_list.append(m.group(1) if m else '')
    data_n_list = ['DATA' + str(i) for i in range(1,7)]
    yymm_cols = zip(data_n_list, date_str_list)
    cols_map = dict(yymm_cols)
    df.rename(columns=cols_map, inplace=True)
    if not len(df):
        print(f'no data found {code}')
        return df
    df['ACC_NM'] = df['ACC_NM'].str.strip().replace(r'[\.*\[\]]', '', regex=True)
    df.set_index(['ACCODE', 'ACC_NM'], inplace=True)
    df = df.iloc[:, 5:11] # 날짜 컬럼만 추출
    df = df.T # Transpose (컬럼, 인덱스 바꾸기)
    df.index = pd.to_datetime(df.index)
    df.index.name = '날짜'
    return df


def finstate_summary(code, fin_type='0', freq='Y'):
    '''
    요약제무제표데이터를 데이터프레임으로 반환합니다
    :param code: 종목코드
    :param fin_type: 재무제표 종류 '0'=주재무제표, '1'=K-GAAP개별, '2'=K-GAAP연결, '3'=K-IFRS별도, '4'=K-IFRS연결
    :param freq: 기간: Y=년(기본), Q=분기, 'A'=연간분기 전체
    '''
    # encparam 읽어오기
    url = 'https://navercomp.wisereport.co.kr/v2/company/c1010001.aspx?cmp_cd=005930'
    html_text = requests.get(url, headers=_WISEREPORT_HEADERS).text

    if not re.search(r"encparam: '(.*?)'", html_text):
        print('encparam not found') # encparam이 없는 경우
        return None
    encparam = re.findall (r"encparam: '(.*?)'", html_text)[0]

    url = f'https://navercomp.wisereport.co.kr/v2/company/ajax/cF1001.aspx?cmp_cd={code}&fin_typ={fin_type}&freq_typ={freq}&encparam={encparam}'
    r = requests.get(url, headers={**_WISEREPORT_HEADERS, 'Referer': url})
    df_list = pd.read_html(io.StringIO(r.text), encoding='euc-kr')
    df = df_list[1]
    df.columns = [col[1] for col in df.columns]
    df.set_index('주요재무정보', inplace=True)
    df.columns = [re.sub(r'[^\.\d]', '', col) for col in df.columns]
    df.columns = [pd.to_datetime(col, format='%Y%m', errors='coerce') for col in df.columns]
    df = df.transpose()
    df.index.name = '날짜'
    return df


def invest_index(code, rpt='5', frq='1', finGubun='IFRSL'):
    '''
    네이버 파이낸스로 부터 투자지표 읽어옵니다
    * code (종목코드): '005930'
    * rpt (종류): '1'=수익성, '2'=성장성, '3'=안정성, '4'=활동성, '5'=가치분석 (기본값)
    * frq (기간): '0'=연간, '1'=분기(기본값)
    * finGubun (구분): 'MAIN'=주재무제표, 'IFRSS'=KIFRS별도, 'IFRSL'=IFRS연결(기본값), 'GAAPS'=GAAP개별, 'GAAPL'=GAAP연결
    '''
    # encparam 읽어오기
    url = 'http://companyinfo.stock.naver.com/v1/company/c1040001.aspx?cmp_cd=005930'
    html_text = requests.get(url, headers=_WISEREPORT_HEADERS).text

    if not re.search(r"encparam: '(.*?)'", html_text):
        print('encparam not found') # encparam이 없는 경우
        return None
    encparam = re.findall (r"encparam: '(.*?)'", html_text)[0]

    # 투자지표 데이터 가져오기
    url = f'http://companyinfo.stock.naver.com/v1/company/cF4002.aspx?' \
          f'cmp_cd={code}&frq={frq}&rpt={rpt}&finGubun={finGubun}&frqTyp={frq}&cn=&encparam={encparam}'

    # DataFrame 생성
    headers={**_WISEREPORT_HEADERS, 'Referer': 'http://companyinfo.stock.naver.com'}
    jo = json.loads(requests.get(url, headers=headers).text)
    df = pd.json_normalize(jo, 'DATA')

    # DATA1~DATA6 컬럼 이름 바꾸기
    jo_yymm = jo['YYMM'][:6]
    date_str_list = []
    for yymm in jo_yymm:
        m = re.search(r'(\d{4}/\d{0,2}).*', yymm)
        date_str_list.append(m.group(1) if m else '')
    data_n_list = ['DATA' + str(i) for i in range(1,7)]
    yymm_cols = zip(data_n_list, date_str_list)
    cols_map = dict(yymm_cols)
    df.rename(columns=cols_map, inplace=True)
    df['ACC_NM'] = df['ACC_NM'].str.strip().replace(r'[\.*\[\]]', '', regex=True)
    df = df.drop_duplicates(['ACCODE', 'ACC_NM'], keep='last')
    df.set_index(['ACCODE', 'ACC_NM'], inplace=True)
    df = df.iloc[:, 5:11] # 날짜 컬럼만 추출
    df = df.T # Transpose (컬럼, 인덱스 바꾸기)
    df = df.dropna(how='all')
    df.index = pd.to_datetime(df.index)
    df.index.name = '날짜'
    return df


_INVESTORS_COLUMNS = {
    # 새 네이버증권(stock.naver.com) 투자자 동향 API 필드 -> 기존 컬럼
    'regularMarketClosingPrice': '종가',
    'regularMarketChangePrice': '전일비',
    'regularMarketChangeRate': '등락률',
    'tradingVolume': '거래량',
    'organizationNetVolume': '기관순매매량',
    'foreignNetVolume': '외국인순매매량',
}

def investors(code, count=20):
    '''
    투자자별 매매 동향을 반환합니다 (기본 최근 20 거래일, KRX 정규장 기준)
    * code: 종목코드
    * count: 가져올 거래일 수
    '''
    url = f'https://stock.naver.com/api/stockSecurity/investor-trend/v2/domestic/{code}'
    headers = {'User-Agent':'Mozilla/5.0 AppleWebKit/537.36 Edg/122.0.0.0'}

    rows, cursor = [], None
    while len(rows) < count:
        params = {'exchangeType': 'krx', 'size': min(count - len(rows), 200)}
        if cursor:
            params['cursor'] = cursor
        r = requests.get(url, params=params, headers=headers)
        r.raise_for_status()
        j = r.json()
        for item in j.get('items') or []:
            krx = item.get('krx')
            if not krx:
                continue
            row = {'날짜': item['localTradedAt']}
            row.update({col: krx.get(key) for key, col in _INVESTORS_COLUMNS.items()})
            row['외국인보유주수'] = item.get('foreignHoldingStockQuantity')
            row['외국인보유율'] = item.get('foreignHoldingRatio')
            rows.append(row)
        cursor = j.get('cursor')
        if not j.get('hasNext') or not cursor:
            break

    if not rows:
        raise Exception(f'invalid stock code or no data: {code}')

    df = pd.DataFrame(rows[:count])
    df['날짜'] = pd.to_datetime(df['날짜'])
    for col in ['종가', '전일비', '거래량', '기관순매매량', '외국인순매매량', '외국인보유주수']:
        df[col] = pd.to_numeric(df[col], errors='coerce').astype('Int64')
    for col in ['등락률', '외국인보유율']:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    return df.sort_values('날짜').set_index('날짜')


def _stock_naver_items(path, params=None):
    '''stock.naver.com 내부 API 의 cursor 페이지를 끝까지 읽어 items 를 모두 반환합니다 (페이지당 최대 100건)'''
    url = 'https://stock.naver.com' + path
    headers = {'User-Agent':'Mozilla/5.0 AppleWebKit/537.36 Edg/122.0.0.0'}
    items, cursor = [], None
    while True:
        q = {**(params or {}), 'size': 100}
        if cursor:
            q['cursor'] = cursor
        r = requests.get(url, params=q, headers=headers)
        r.raise_for_status()
        j = r.json()
        items.extend(j.get('items') or [])
        cursor = j.get('cursor')
        if not j.get('hasNext') or not cursor:
            break
    return items


def sector_stock_list(verbose=False):
    '''
    업종별 종목리스트 데이터를 가져옵니다

    반환값(DataFrame): 컬럼=[종목코드,종목명,시장,업종명,업종코드,종류]
    * 시장: KOSPI, KOSDAQ, KONEX
    * 종류: stock, etf, etn, konex ('기타' 업종에 ETF·ETN 이 들어 있습니다)
    '''
    sectors = _stock_naver_items('/api/stockSecurity/rankings/v2/domestic/industries')

    row_list = []
    for ix, sector in enumerate(sectors):
        sector_name, sector_no = sector['name'], sector['code']
        stocks = _stock_naver_items(f'/api/domestic/market/upjong/{sector_no}/stocklist')
        if verbose:
            print(f'{ix:2} {sector_name}({len(stocks)}종목) https://stock.naver.com/market/stock/kr/industry/{sector_no}')
        for s in stocks:
            row_list.append([s['itemCode'], s['itemName'], s['marketType'], sector_name, sector_no, s.get('stockEndType')])
    sector_stocks = pd.DataFrame(row_list, columns=['종목코드', '종목명', '시장', '업종명', '업종코드', '종류'])
    return sector_stocks

def __up(sosok=0):
    url = f'https://finance.naver.com/sise/sise_rise.naver?sosok={sosok}'

    # 거래량, 거래대금(백만), 매수호가, 시가총액(억), 영업이익(억), PER(배): cookies = {'field_list': '2|06108810'}
    # 시가, 매도호가, 자산총계(억), 영업이익증가율, ROE(%): cookies = {'field_list': '2|01882048'}
    # 고가, 매수총잔량, 외국인비율, 부채총계(억), 당기순이익(억), ROA(%): cookies = {'field_list': '12|00441424'}
    # 저가, 매도총잔량, 상장주식수(천주), 매출액(억), 주당순이익(원), PBR(배): cookies = {'field_list': '12|00234202'}
    # 매출액증가율, 보통주배당금(원), 유보율(%): cookies = {'field_list': '12|00000181'}

    field_list = [
        # field_list, columns
        ('2|06108810', ['N', '종목명', '현재가', '전일비', '등락률', '거래량', '거래대금', '매수호가', '시가총액', '영업이익', 'PER']),
        ('2|01882048', ['시가', '매도호가', '전일거래량', '자산총계', '영업이익증가율', 'ROE']),
        ('2|00441424', ['고가', '매수총잔량', '외국인비율', '부채총계', '당기순이익', 'ROA']),
        ('2|00234202', ['저가', '매도총잔량', '상장주식수', '매출액', '주당순이익', 'PBR']),
        ('2|00000181', ['매출액증가율', '보통주배당금', '유보율']),
    ]

    up = pd.DataFrame()
    up['시장'] = sosok

    for field in field_list:
        f, cols = field
        cookies = {'field_list': f}
        html = requests.get(url, cookies=cookies).text
        df = pd.read_html(html)[1]
        if len(df) == 0:
            break
        up[field[1]] = df[field[1]]

    if len(up) == 0:
        return up
    soup = BeautifulSoup(html, 'lxml')
    table = soup.find_all('table')[1]
    trs = table.find_all('tr')

    codes = []
    for tr in trs[1:]:
        tds = tr.find_all('td')
        code = tds[1].a['href'].split('=')[1] if len(tds) >= 2 else None
        codes.append(code)

    up.insert(1, '종목코드', codes)
    up.dropna(how='all', inplace=True)
    up.reset_index(drop=True, inplace=True)
    up['등락률'] = up['등락률'].astype(str).str.replace('%', '').replace(',', '').astype(float) / 100.0
    up['ROE'] = up['ROE'] / 100.0
    up['ROA'] = up['ROA'] / 100.0
    up['유보율'] = up['유보율'] / 100.0

    up = up[['N', '종목코드', '종목명', '현재가', '전일비', '등락률',
        '거래량', '시가', '고가', '저가', '매수호가', '매도호가', '매수총잔량', '매도총잔량',
        '거래대금', '전일거래량', '외국인비율', '상장주식수', '시가총액', '자산총계', '부채총계',
        '매출액', '매출액증가율', '영업이익', '영업이익증가율', '당기순이익', '주당순이익', '보통주배당금',
        'PER', 'ROE', 'ROA', 'PBR', '유보율']]
    return up

def up():
    return pd.concat([__up(0), __up(1)]).sort_values('등락률', ascending=False)


def free_float_rate(code):
    '''
    유동비율을 반환합니다 (100% 기준)
    * code: 종목코드
    '''
    url = f'https://navercomp.wisereport.co.kr/v2/company/c1070001.aspx?cmp_cd={code}'
    df_list = pd.read_html(io.StringIO(requests.get(url, headers=_WISEREPORT_HEADERS).text))
    df = df_list[1]
    return float(df[('유동주식', '유동주식비율')][0].replace('%', ''))


class NaverSnapReader:
    def __init__(self, ticker):
        self.ticker = ticker.upper()

    def read(self):
        if self.ticker.startswith('NAVER/FINSTATE'):
            tokens = self.ticker.split('/')
            if len(tokens) < 3:
                usage_text = '''Usage examples:
                NAVER/FINSTATE/005930
                NAVER/FINSTATE-Q/005930
                NAVER/FINSTATE-Q1/005930
                NAVER/FINSTATE-Y/005930
                NAVER/FINSTATE-Y3/005930
                '''
                raise ValueError(usage_text)
            fin_type, freq='0', 'Y' # default
            if '-' in tokens[1]:
                for ch in tokens[1].split('-')[1]: # for each char in options
                    fin_type = ch if ch in '01234' else fin_type
                    freq = ch if ch in 'YQA' else freq
            code = tokens[2]
            return finstate_summary(code, fin_type, freq)
        elif self.ticker.startswith('NAVER/INVESTORS'):
            tokens = self.ticker.split('/')
            if len(tokens) < 3:
                usage_text = '''Usage examples:
                NAVER/INVESTORS/005930
                NAVER/INVESTORS/000660
                '''
                raise ValueError(usage_text)
            return investors(tokens[2])
        else:
            raise NotImplementedError(f'"{self.ticker}" is not implemented')
