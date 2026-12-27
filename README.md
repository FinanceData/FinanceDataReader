# FinanceDataReader
Open Source Financial data reader

**한국어** | [English](https://github.com/FinanceData/FinanceDataReader/blob/master/README.en.md)

# Overview
FinanceDataReader는 주가, 지수, 환율, 상품, 경제지표 같은 금융 데이터를 한 줄로 가져오는 파이썬 라이브러리입니다. <br>
별도의 회원가입, 인증, API 키 설정 없이 설치만 하면 바로 데이터를 가져올 수 있도록 만들었습니다. <br>
주요 기능은 다음과 같습니다.

* 시장별 상장 종목 리스팅: 'KRX', 'KOSPI', 'KOSDAQ', 'KONEX'
* 해외 거래소 상장 종목 리스팅: 'NASDAQ', 'NYSE', 'AMEX', 'S&P500', 'SSE'(상해), 'SZSE'(심천), 'HKEX'(홍콩), 'TSE'(도쿄), 'HOSE'(호치민)
* KRX 특수 리스팅: 'KRX-DELISTING'(상장폐지종목), 'KRX-ADMIN'(관리종목), 'KRX-MARCAP'(시가총액)
* ETF 리스팅: 'ETF/KR'
* 국내 개별종목 가격: '005930'(삼성전자), '000660'(SK하이닉스) ...
* 해외 개별종목 가격: 'AAPL', 'AMZN', 'GOOG' ... (거래소 지정 가능)
* 지수: 'KS11'(코스피), 'KQ11'(코스닥), 'KS200'(코스피 200), 'DJI'(다우존스), 'IXIC'(나스닥), 'S&P500' ...
* 환율: 'USD/KRW', 'USD/EUR', 'CNY/KRW' ... (조합 가능)
* 암호화폐: 'BTC/USD', 'ETH/KRW' ...
* 국내 금시세(원/g), 휘발유·경유 평균가(원/L): 'KRX:04020000', 'NAVER:OIL_GSL', 'NAVER:OIL_LO'
* 국채 수익률: 'KR10YT=RR', 'US10YT=RR' ...
* 경제지표: FRED('FRED:M2' ...), 한국은행 ECOS('ECOS:722Y001/0101000', 'ECOS-KEYSTAT:K051' ...)


# Install

```bash
pip install finance-datareader
```

또는 [uv](https://docs.astral.sh/uv/)를 사용하는 경우:

```bash
uv add finance-datareader          # 프로젝트 의존성으로 추가
uv tool install finance-datareader # CLI 도구로 글로벌 설치
```

# CLI

`fdr` 명령어를 사용하여 터미널에서 직접 금융 데이터를 조회할 수 있습니다.

```bash
# 설치 없이 바로 실행
uvx --from finance-datareader fdr price AAPL --start 2024

# 또는 uv tool 설치 후 사용
uv tool install finance-datareader
```

### 가격 데이터 조회 (price)
```bash
fdr price 005930 --start 2024              # 삼성전자 2024년~현재
fdr price AAPL -s 2024-01-01 -e 2024-06-30 # Apple 기간 지정
fdr price KS11 -s 2024                     # 코스피 지수
fdr price FRED:DEXKOUS -s 2020             # FRED 달러/원 환율
fdr price USD/KRW -s 2024                  # 달러 원화 환율
fdr price KRX:04020000 -s 2024             # 국내 금시세 (원/g)
```

### 스냅샷 데이터 조회 (snap)
```bash
fdr snap KRX/INDEX/LIST                    # KRX 전체 지수 목록
fdr snap KRX/INDEX/STOCK/1001              # 코스피 지수 구성종목
fdr snap NAVER/FINSTATE/005930             # 삼성전자 재무제표(연간)
fdr snap NAVER/FINSTATE-1Q/005930          # 삼성전자 분기 재무제표 별도
fdr snap NAVER/FINSTATE-2Q/005930          # 삼성전자 분기 재무제표 연결
fdr snap ECOS/KEYSTAT/LIST                 # 100대 경제지표
```

### 종목 리스팅 (listing)
```bash
fdr listing KRX                            # KRX 전종목
fdr listing KOSPI                          # KOSPI 종목
fdr listing NASDAQ                         # 나스닥 종목
fdr listing "S&P500"                       # S&P500 종목
fdr listing ETF/KR                         # 한국 ETF 전종목
```

### 출력 형식
모든 데이터 명령에 `-f` 옵션으로 출력 형식을 지정할 수 있습니다:
```bash
fdr price AAPL -s 2024 -f csv              # CSV
fdr price AAPL -s 2024 -f json             # JSON
fdr price AAPL -s 2024 -f markdown         # Markdown 테이블
fdr listing KRX -f csv > krx_stocks.csv    # 파일로 저장
```

# AI에서 활용하기
Claude Code, Codex CLI, Gemini CLI처럼 터미널 명령을 실행할 수 있는 AI 도구는 `fdr` 명령어로 금융 데이터를 직접 가져와 분석할 수 있습니다. API 키나 별도의 서버 설정은 필요 없습니다.

### 바로 요청하기
`fdr`를 설치한 뒤(`uv tool install finance-datareader`) AI에게 다음과 같이 요청합니다.

```text
fdr 명령어로 삼성전자(005930)와 SK하이닉스(000660)의 2024년 이후 주가를 받아서 수익률을 비교해줘.
사용법은 fdr --help 로 확인해.
```

```text
fdr 로 원/달러 환율(USD/KRW)과 코스피(KS11)를 2024년부터 받아서 월별 상관관계를 분석하고 차트로 그려줘.
```

```text
fdr snap NAVER/FINSTATE/005930 으로 삼성전자 재무제표를 받아서 최근 실적 변화를 요약해줘.
```

### 프로젝트에 사용법 알려주기
아래 내용을 프로젝트의 `AGENTS.md`(Codex 등)나 `CLAUDE.md`(Claude Code), `GEMINI.md`(Gemini CLI)에 넣어 두면, 매번 설명하지 않아도 AI가 `fdr`를 사용합니다.

```markdown
## 금융 데이터 조회
금융 데이터가 필요하면 `fdr` 명령어를 사용한다. 설치되어 있지 않으면 `uvx --from finance-datareader fdr` 로 실행한다.

- 가격, 지수, 환율, 경제지표: `fdr price 심볼 -s 시작일 -e 종료일 -f csv`
  - 심볼 예: 005930(삼성전자), AAPL, KS11(코스피), "S&P500", USD/KRW, BTC/USD, FRED:DGS10
- 종목 목록: `fdr listing KRX -f csv` (KOSPI, KOSDAQ, NASDAQ, NYSE, "S&P500", ETF/KR 등)
- 재무제표: `fdr snap NAVER/FINSTATE/005930`
- 가격은 CSV로 받는다. 0.9.210 이하 버전의 JSON 출력에는 날짜가 들어 있지 않다.
- 시작일을 항상 지정한다. 결과가 길면 파일로 저장하고 필요한 부분만 읽는다.
- 저장한 CSV를 pandas로 읽을 때 종목코드는 문자열로 읽는다: `dtype={'Code': str}`
- KRX 데이터(`fdr listing KRX`, KS11, `KRX:` 심볼 등)는 한 번에 하나씩 조회하고 받은 파일을 다시 쓴다.
  접속 제한 오류가 나면 다시 시도하지 않는다.
- 조회에 실패하면(종료 코드 1) 값을 추측하지 말고 오류를 그대로 알린다.
```

`S&P500`처럼 `&`가 들어간 심볼은 셸에서 따옴표로 감싸야 합니다(`"S&P500"`).

### 알아 두기
* AI 도구가 클라우드에서 실행되면 네트워크 정책 때문에 데이터 소스에 접속하지 못할 수 있습니다. 이때는 PC에서 실행하세요.
* AI가 짧은 시간에 여러 번 조회하면 KRX가 IP를 제한할 수 있습니다. [KRX 데이터와 알려진 제한](#krx-데이터와-알려진-제한)을 확인하세요.
* AI의 분석에는 오류가 있을 수 있습니다. 중요한 수치는 원본 데이터와 비교해 확인하세요.

# 라이브러리 사용하기
지원하는 거래소: KRX(한국거래소), NYSE(뉴욕증권거래소), NASDAQ(나스닥), AMEX(아멕스), SSE(상해), SZSE(심천), HKEX(홍콩), TSE(도쿄), HOSE(호치민)

```python

import FinanceDataReader as fdr

# KOSPI Index 코스피 지수 데이터
df = fdr.DataReader('KS11', '2020') # 2020-01-01 ~ 현재
df = fdr.DataReader('KS11', '2022-01-01', '2022-12-31') # 2022-01-01 ~ 2022-12-31

# KRX Indices 국내 지수 데이터
df = fdr.DataReader('KS11') # KOSPI 지수 (KRX)
df = fdr.DataReader('KQ11') # KOSDAQ 지수 (KRX)
df = fdr.DataReader('KS200') # KOSPI 200 (KRX, '^KS200'도 같은 데이터)
df = fdr.DataReader('KRX-INDEX:1028', '2023') # KRX 지수코드로 지정 (1001: 코스피, 2001: 코스닥, 1028: 코스피 200)

# US market Indices 미국 시장 지수 데이터
df = fdr.DataReader('DJI') # 다우존스 지수 (DJI - Dow Jones Industrial Average)
df = fdr.DataReader('IXIC') # 나스닥 종합지수 (IXIC - NASDAQ Composite)
df = fdr.DataReader('S&P500') # S&P500 지수 (NYSE)
df = fdr.DataReader('RUT') # 러셀2000 지수 (RUT - US Small Cap 2000)
df = fdr.DataReader('VIX') # VIX지수 (VIX - CBOE Volatility Index)

# Global Indices 글로벌 지수 데이터
df = fdr.DataReader('SSEC') # 상해 종합지수 Shanghai (SSEC -Shanghai Composite)
df = fdr.DataReader('HSI') # 항셍지수 (HSI - Hang Seng)
df = fdr.DataReader('N225') # 일본 닛케이지수 (N225 - Nikkei 225)
df = fdr.DataReader('FTSE') # 영국 FTSE100 (FTSE 100 - Financial Times Stock Exchange)
df = fdr.DataReader('FCHI') # 프랑스 FCHI 지수 (CAC 40 - CAC quarante)
df = fdr.DataReader('GDAXI') # 독일 닥스지수  (DAX30 - germany-30)

# KRX stock price 국내 시장 개별종목 (네이버, 1990년 이후 전체)
df = fdr.DataReader('005930') # 삼성전자
df = fdr.DataReader('000660') # SK하이닉스
df = fdr.DataReader('068270') # 셀트리온

# 더 오래된 국내 종목 데이터는 야후 파이낸스 (2000년 ~ 현재)
df = fdr.DataReader('YAHOO:005930.KS', '2000') # 삼성전자 (코스피 종목은 .KS, 코스닥 종목은 .KQ)

# 여러 종목 종가(Close) 한번에
# 삼성전자(005930), SK하이닉스(000660), 기아(000270), 카카오(035720), KB금융(105560)
df = fdr.DataReader('005930,000660,000270,035720,105560', '2020') # 2020년 ~ 현재

# US stock price 미국 시장 개별종목
df = fdr.DataReader('AAPL', '2017') # Apple(AAPL), 2017-01-01 ~ 현재
df = fdr.DataReader('AMZN', '2017', '2019-12-31') # AMAZON(AMZN), 2017~2019 (3년)
df = fdr.DataReader('F', '1980-01-01', '2023-10-01') # Ford 자동차(F) (40년간)

# 여러종목 한번에 종가(Close) 데이터
df = fdr.DataReader('AAPL, TSLA, AMZN', '2020') # 애플, 테슬라, 아마존 (2020년 ~ 현재)

# 데이터 소스 지정하기
df = fdr.DataReader('NAVER:000150', '2020-01-01') # 두산(000150) (네이버 파이낸스)
df = fdr.DataReader('YAHOO:000150.KS', '2020-01-01') # 두산(000150) (야후 파이낸스)

# TSE (도쿄증권거래소)
df = fdr.DataReader('TSE:7203', '2020-01-01') # Toyota Motor Corp 토요타 자동차(7203)
df = fdr.DataReader('TSE:9984', '2020-01-01') # SoftBank Group Corp 소프트뱅크그룹(9984)

# HOSE (호치민증권거래소)
df = fdr.DataReader('HOSE:VCB', '2020-01-01') # 베트남 무역은행(VCB)
df = fdr.DataReader('HOSE:VIC') # Vingroup (JSC)

# 상품 선물 가격 데이터
df = fdr.DataReader('CL=F') # WTI유 선물 Crude Oil (NYMEX)
df = fdr.DataReader('BZ=F') # 브렌트유 선물 Brent Oil (NYMEX)
df = fdr.DataReader('NG=F') # 천연가스 선물 (NYMEX)
df = fdr.DataReader('GC=F') # 금 선물 (COMEX)
df = fdr.DataReader('SI=F') # 은 선물 (COMEX)
df = fdr.DataReader('HG=F') # 구리 선물 (COMEX)

# 국내 금시세, 휘발유·경유 평균가 (네이버, 종가와 등락률만 제공)
df = fdr.DataReader('KRX:04020000') # 국내 금 원/g, KRX 금시장 (2014-03-24 ~ 현재, 'NAVER:M04020000'도 같음)
df = fdr.DataReader('NAVER:OIL_GSL') # 휘발유 전국 평균가 원/L (2008-04-15 ~ 현재)
df = fdr.DataReader('NAVER:OIL_LO') # 경유 전국 평균가 원/L (2008-04-15 ~ 현재)
df = fdr.DataReader('NAVER:OIL_GSL,OIL_LO') # 휘발유, 경유 종가 한번에

# 환율: 여러 조합 가능(KRW, USD, EUR, CNY, JPY, CHF, GBP, HKD, AUD 등 주요 통화)
df = fdr.DataReader('USD/KRW') # 달러 원화
df = fdr.DataReader('USD/EUR') # 달러 유로화
df = fdr.DataReader('USD/CNY') # 달러 위엔화
df = fdr.DataReader('CNY/KRW') # 위엔화 원화
df = fdr.DataReader('EUR/CNY') # 유로화 위엔화
df = fdr.DataReader('GBP/USD') # 파운드 달러

# 암호화폐 가격 데이터 (원화, 달러)
# ('코인/통화' 형식. Yahoo Finance 에 있는 코인을 지원합니다. 통화와 코드가 같은 코인은 'MNT-USD' 처럼 '-' 로 조회합니다)
df = fdr.DataReader('BTC/KRW') # 비트코인/원화
df = fdr.DataReader('ETH/KRW') # 이더리움/원화
df = fdr.DataReader('BTC/USD') # 비트코인/달러
df = fdr.DataReader('ETH/USD') # 이더리움/달러

# 미국 국채 채권 수익률 (야후 파이낸스, 1980년 ~)
df = fdr.DataReader('US5YT')   # 5년 만기 미국국채 수익률
df = fdr.DataReader('US10YT') # 10년 만기 미국국채 수익률
df = fdr.DataReader('US30YT') # 30년 만기 미국국채 수익률

# 국채 수익률 (네이버, 최근 약 3년)
df = fdr.DataReader('KR10YT=RR') # 한국 국고채 10년
df = fdr.DataReader('KR1YT=RR,KR3YT=RR,KR10YT=RR') # 한국 국고채 1년, 3년, 10년 한번에
df = fdr.DataReader('US10YT=RR') # 미국 국채 10년

# 종목 리스팅
# KRX 상장회사(발행회사)목록 (가격 중심, 주식 종목) - 시가총액순
stocks = fdr.StockListing('KRX') # KRX 종목(=코스피+코스닥+코넥스)
stocks = fdr.StockListing('KOSPI') # KOSPI 종목
stocks = fdr.StockListing('KOSDAQ') # KOSDAQ 종목
stocks = fdr.StockListing('KONEX') # KONEX종목

## KRX 전종목 목록 (설명 중심, 주식+펀드등 전종목)
stocks = fdr.StockListing('KRX-DESC') # 한국거래소 종목
stocks = fdr.StockListing('KOSPI-DESC') # KOSPI 종목
stocks = fdr.StockListing('KOSDAQ-DESC') # KOSDAQ 종목
stocks = fdr.StockListing('KONEX-DESC') # KONEX 종목

## KRX 특수 종목 리스팅 (상장폐지 종목, 관리종목, 시가총액)
stocks = fdr.StockListing('KRX-DELISTING') # 상장폐지 종목 전체
stocks = fdr.StockListing('KRX-ADMIN') # KRX 관리종목
stocks = fdr.StockListing('KRX-MARCAP') # KRX 시가총액

## US Market listings 미국 시장 거래소별 전종목 리스팅
stocks = fdr.StockListing('S&P500') # S&P500 종목
stocks = fdr.StockListing('NASDAQ') # 나스닥 (NASDAQ) 종목
stocks = fdr.StockListing('NYSE') # 뉴욕증권거래소 (NYSE) 종목

## Global Market listings 글로벌 시장 거래소별 전종목 리스팅
stocks = fdr.StockListing('SSE') # 상하이 증권거래소 (SSE) 종목
stocks = fdr.StockListing('SZSE') # 선전 증권거래소 (SZSE) 종목
stocks = fdr.StockListing('HKEX') # 홍콩 증권거래소 (HKEX) 종목
stocks = fdr.StockListing('TSE') # 도쿄 증권거래소 (TSE) 종목
stocks = fdr.StockListing('HOSE') # 호찌민 증권거래소 (HOSE) 종목

## KRX ETFs
etfs = fdr.StockListing('ETF/KR') # 한국 ETF 전종목

# FRED 데이터
df = fdr.DataReader('FRED:M2') #  M2 통화량
df = fdr.DataReader('FRED:NASDAQCOM') # NASDAQCOM 나스닥종합지수
df = fdr.DataReader('FRED:T10Y2Y') # 미국 장단기금리차 (1980년 ~)

## 달러 인덱스
df = fdr.DataReader('^NYICDX') # ICE U.S. Dollar Index (^NYICDX) 달러인덱스 (1980~현재)

## FRED 데이터 여러 항목 한번에
df = fdr.DataReader('FRED:M2,HSN1F,NASDAQCOM')  # M2 통화량, HSN1F 주택판매지수, NASDAQCOM 나스닥종합지수

# 한국은행 ECOS 데이터 (API 키 없이 사용)
## 'ECOS:통계표코드/항목코드' (코드는 ECOS 통계검색 화면에서 확인)
df = fdr.DataReader('ECOS:722Y001/0101000', '2020') # 한국은행 기준금리

## 100대 통계지표 ('ECOS-KEYSTAT:키')
keystat = fdr.SnapDataReader('ECOS/KEYSTAT/LIST') # 100대 통계지표 목록과 키
df = fdr.DataReader('ECOS-KEYSTAT:K051') # 100대 통계지표 중 K051

## KRX 지수 목록과 지수 구성종목
df = fdr.SnapDataReader('KRX/INDEX/LIST') # KRX 전체 지수목록
df = fdr.SnapDataReader('KRX/INDEX/STOCK/1001') # 코스피 지수 구성종목

## 재무제표
fs = fdr.SnapDataReader('NAVER/FINSTATE/005930') # 연간 주재무제표

fs = fdr.SnapDataReader('NAVER/FINSTATE-Y/005930') # 연간 주재무(='NAVER/FINSTATE-2Y/005930')
fs = fdr.SnapDataReader('NAVER/FINSTATE-1Y/005930') # 연간 K-IFRS 별도
fs = fdr.SnapDataReader('NAVER/FINSTATE-2Y/005930') # 연간 K-IFRS 연결
fs = fdr.SnapDataReader('NAVER/FINSTATE-3Y/005930') # 연간 K-GAAP 개별
fs = fdr.SnapDataReader('NAVER/FINSTATE-4Y/005930') # 연간 K-GAAP 연결

fs = fdr.SnapDataReader('NAVER/FINSTATE-Q/005930') # 분기 주재무(='NAVER/FINSTATE-2Q/005930')
fs = fdr.SnapDataReader('NAVER/FINSTATE-1Q/005930') # 분기 K-IFRS 별도
fs = fdr.SnapDataReader('NAVER/FINSTATE-2Q/005930') # 분기 K-IFRS 연결
fs = fdr.SnapDataReader('NAVER/FINSTATE-3Q/005930') # 분기 K-GAAP 개별
fs = fdr.SnapDataReader('NAVER/FINSTATE-4Q/005930') # 분기 K-GAAP 연결

## 데이터 소스 지정
# 지정하지 않은 경우 (네이버, 1990년 이후 전체)
fdr.DataReader('000100') # (기간 지정 하지 않은 경우)
fdr.DataReader('000100', '2023') # 2023년 ~ 현재까지 가격 데이터
fdr.DataReader('000100', '2023', '2024') # 2023년 데이터

# NAVER (1990년 이후 전체)
fdr.DataReader('NAVER:000100') # 1990년 이후 전체
fdr.DataReader('NAVER:000100', '2023') # 2023년 ~ 현재까지 가격 데이터
fdr.DataReader('NAVER:000100', '2023', '2024') # 2023년 데이터

# YAHOO (2000년 이후 데이터)
fdr.DataReader('YAHOO:000100.KS') # 2000년 이후 데이터
fdr.DataReader('YAHOO:000100.KS', '2023') # 2023년 ~ 현재까지 가격 데이터
fdr.DataReader('YAHOO:000100.KS', '2023', '2024') # 2023년 데이터
```

## KRX 데이터와 알려진 제한
* KRX 데이터는 [KRX Data Marketplace](https://data.krx.co.kr)에서 직접 조회합니다. 로그인이나 인증은 필요 없습니다(2026-12-25부터 KRX 통계 조회에 로그인이 필요 없습니다).
* **KRX는 이용약관에서 자동화 수단을 이용한 정보의 무단 수집·복제·배포를 금지하며, 자동화된 대량 조회를 감지하면 해당 IP의 접속을 1일간 제한합니다.** 이용 조건을 확인하고 필요한 만큼만 조회하세요.
  * 요청은 0.5초 이상 간격을 두고 하나씩 보내지만, 이 간격이 제한을 막아 주지는 않습니다. 기간은 2년 단위로 나누어 요청하므로 기간이 길수록 요청이 많아집니다. 시작일을 지정하고, 받은 데이터는 저장해서 다시 쓰세요.
  * 접속이 제한되면 `KrxAccessRestrictedError`(`ValueError`)가 발생합니다. 제한이 풀린 뒤 종목 수와 기간을 줄여 조회하세요.
* `KRX-DESC` 등 `-DESC` 목록의 업종, 주요제품, 상장일, 결산월, 대표자, 홈페이지, 지역은 [KIND](https://kind.krx.co.kr)에서 조회합니다. 클라우드 등 일부 환경에서는 KIND 접속이 거부되며, 이때는 경고를 내고 해당 컬럼을 빈 값으로 반환합니다.
* `KRX:005930`, `KRX-DELISTING:036360` 개별종목 가격은 액면분할 등이 반영되지 않은 원주가이며 1995-05-02부터 제공됩니다. 여러 종목이나 긴 기간의 수정주가는 기본 소스(`005930`)를 사용하세요.
* 국내 종목 가격의 기본 소스(네이버)는 1990년 이후(그 뒤에 상장한 종목은 상장일부터) 전체 기간을 제공합니다. `NAVER:KOSPI` 같은 네이버 지수 심볼은 최근 3,000 거래일까지만 제공합니다.

## Using FinanceDataReader
* [Quick-Start](https://github.com/FinanceData/FinanceDataReader/wiki/Quick-Start)
* [Quick-Reference (Symbol List)](https://github.com/FinanceData/FinanceDataReader/wiki/Quick-Reference)
* [Release Notes](https://github.com/FinanceData/FinanceDataReader/wiki/Release-Notes)

## Tutorials
* [FRED 주요 경기 선행 지표](https://financedata.notion.site/FRED-FinanceDataReader-bfb0779c50254b138cb96416583130b9?pvs=4)
* [여러 종목 가격을 한번에](https://financedata.notion.site/FinanceDataReader-d976a299889143519793bcc45e491a73?pvs=4)

## FinanceDataReader Notebooks
* [S&P500 가격 데이터 수집과 수익률 분석](https://nbviewer.jupyter.org/710b8f0a4bd9a8df91ae1be6c7e838b1)
* [S&P500 팩터 데이터 수집과 분석](https://nbviewer.jupyter.org/35a1b0d5248bc9b09513e53be437ac42)

---
**2018-2026 [FinanceData.KR](https://financedata.github.io/)**
