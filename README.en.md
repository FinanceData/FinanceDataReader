# FinanceDataReader
Open Source Financial data reader

[한국어](https://github.com/FinanceData/FinanceDataReader/blob/master/README.md) | **English**

# Overview
FinanceDataReader is a Python library that fetches financial data such as stock prices, indices, exchange rates, commodities and economic indicators in one line. <br>
It needs no sign-up, authentication or API key: install it and start fetching data. <br>
The main features are:

* Korean stock listings: 'KRX', 'KOSPI', 'KOSDAQ', 'KONEX'
* Global stock listings: 'NASDAQ', 'NYSE', 'AMEX', 'S&P500', 'SSE' (Shanghai), 'SZSE' (Shenzhen), 'HKEX' (Hong Kong), 'TSE' (Tokyo), 'HOSE' (Ho Chi Minh)
* Special KRX listings: 'KRX-DELISTING' (delisted), 'KRX-ADMIN' (administrative issues), 'KRX-MARCAP' (market cap)
* ETF listings: 'ETF/KR'
* Korean stock prices: '005930' (Samsung Electronics), '000660' (SK hynix) ...
* Global stock prices: 'AAPL', 'AMZN', 'GOOG' ... (the exchange can be specified)
* Indices: 'KS11' (KOSPI), 'KQ11' (KOSDAQ), 'KS200' (KOSPI 200), 'DJI' (Dow Jones), 'IXIC' (NASDAQ), 'S&P500' ...
* Exchange rates: 'USD/KRW', 'USD/EUR', 'CNY/KRW' ... (any supported pair)
* Cryptocurrencies: 'BTC/USD', 'ETH/KRW' ...
* Korean domestic gold (KRW/g) and average gasoline and diesel prices (KRW/L): 'KRX:04020000', 'NAVER:OIL_GSL', 'NAVER:OIL_LO'
* Government bond yields: 'KR10YT=RR', 'US10YT=RR' ...
* Economic indicators: FRED ('FRED:M2' ...) and Bank of Korea ECOS ('ECOS:722Y001/0101000', 'ECOS-KEYSTAT:K051' ...)


# Install

```bash
pip install finance-datareader
```

Or with [uv](https://docs.astral.sh/uv/):

```bash
uv add finance-datareader          # add as a project dependency
uv tool install finance-datareader # install the CLI globally
```

# CLI

The `fdr` command fetches financial data straight from the terminal.

```bash
# run without installing
uvx --from finance-datareader fdr price AAPL --start 2024

# or install it as a uv tool
uv tool install finance-datareader
```

### Prices (price)
```bash
fdr price 005930 --start 2024              # Samsung Electronics, 2024 to today
fdr price AAPL -s 2024-01-01 -e 2024-06-30 # Apple, a date range
fdr price KS11 -s 2024                     # KOSPI index
fdr price FRED:DEXKOUS -s 2020             # USD/KRW from FRED
fdr price USD/KRW -s 2024                  # USD/KRW exchange rate
fdr price KRX:04020000 -s 2024             # Korean domestic gold (KRW/g)
```

### Snapshots (snap)
```bash
fdr snap KRX/INDEX/LIST                    # all KRX indices
fdr snap KRX/INDEX/STOCK/1001              # KOSPI constituents
fdr snap NAVER/FINSTATE/005930             # Samsung Electronics annual financial statements
fdr snap NAVER/FINSTATE-1Q/005930          # quarterly, separate
fdr snap NAVER/FINSTATE-2Q/005930          # quarterly, consolidated
fdr snap ECOS/KEYSTAT/LIST                 # Bank of Korea 100 key statistics
```

### Listings (listing)
```bash
fdr listing KRX                            # all KRX stocks
fdr listing KOSPI                          # KOSPI stocks
fdr listing NASDAQ                         # NASDAQ stocks
fdr listing "S&P500"                       # S&P 500 stocks
fdr listing ETF/KR                         # all Korean ETFs
```

### Output format
Every data command takes `-f` to choose the output format:
```bash
fdr price AAPL -s 2024 -f csv              # CSV
fdr price AAPL -s 2024 -f json             # JSON
fdr price AAPL -s 2024 -f markdown         # Markdown table
fdr listing KRX -f csv > krx_stocks.csv    # save to a file
```

# Using it with AI tools
AI tools that can run terminal commands, such as Claude Code, Codex CLI and Gemini CLI, can fetch and analyze financial data with the `fdr` command. No API key or server setup is needed.

### Just ask
Install `fdr` (`uv tool install finance-datareader`), then ask the AI, for example:

```text
Use the fdr command to get Apple (AAPL) and Microsoft (MSFT) prices since 2024 and compare their returns.
Run fdr --help for usage.
```

```text
Use fdr to get USD/KRW and the KOSPI index (KS11) since 2024, analyze their monthly correlation
and draw a chart.
```

```text
Run fdr snap NAVER/FINSTATE/005930 to get Samsung Electronics' financial statements
and summarize the recent changes.
```

### Describe it once per project
Put this in your project's `AGENTS.md` (Codex and others), `CLAUDE.md` (Claude Code) or `GEMINI.md` (Gemini CLI), and the AI can use `fdr` without being told each time.

```markdown
## Financial data
Use the `fdr` command for financial data. If it is not installed, run it with `uvx --from finance-datareader fdr`.

- Prices, indices, exchange rates, economic data: `fdr price SYMBOL -s START -e END -f csv`
  - Symbols: 005930 (Samsung Electronics), AAPL, KS11 (KOSPI), "S&P500", USD/KRW, BTC/USD, FRED:DGS10
- Stock lists: `fdr listing KRX -f csv` (also KOSPI, KOSDAQ, NASDAQ, NYSE, "S&P500", ETF/KR)
- Financial statements: `fdr snap NAVER/FINSTATE/005930`
- Get prices as CSV. In version 0.9.210 and earlier, the JSON output does not contain dates.
- Always set a start date. Save long results to a file and read only what you need.
- When reading a saved CSV with pandas, read stock codes as strings: `dtype={'Code': str}`
- Request KRX data (`fdr listing KRX`, KS11, `KRX:` symbols) one at a time and reuse saved files.
  Do not retry after an access restriction error.
- If a request fails (exit code 1), report the error. Do not guess values.
```

In a shell, quote symbols that contain `&`, as in `"S&P500"`.

### Good to know
* An AI tool running in the cloud may not reach the data sources because of its network policy. Run it on your own computer in that case.
* KRX may block your IP if the AI sends many requests in a short time. See [KRX data and known limitations](#krx-data-and-known-limitations).
* AI analysis can be wrong. Check important figures against the original data.

# Using the library
Supported exchanges: KRX (Korea Exchange), NYSE, NASDAQ, AMEX, SSE (Shanghai), SZSE (Shenzhen), HKEX (Hong Kong), TSE (Tokyo), HOSE (Ho Chi Minh)

```python

import FinanceDataReader as fdr

# KOSPI index
df = fdr.DataReader('KS11', '2020') # 2020-01-01 to today
df = fdr.DataReader('KS11', '2022-01-01', '2022-12-31') # 2022-01-01 to 2022-12-31

# Korean indices
df = fdr.DataReader('KS11') # KOSPI (KRX)
df = fdr.DataReader('KQ11') # KOSDAQ (KRX)
df = fdr.DataReader('KS200') # KOSPI 200 (KRX; '^KS200' gives the same data)
df = fdr.DataReader('KRX-INDEX:1028', '2023') # by KRX index code (1001: KOSPI, 2001: KOSDAQ, 1028: KOSPI 200)

# US indices
df = fdr.DataReader('DJI') # Dow Jones Industrial Average
df = fdr.DataReader('IXIC') # NASDAQ Composite
df = fdr.DataReader('S&P500') # S&P 500 (NYSE)
df = fdr.DataReader('RUT') # Russell 2000 (US Small Cap 2000)
df = fdr.DataReader('VIX') # CBOE Volatility Index

# Global indices
df = fdr.DataReader('SSEC') # Shanghai Composite
df = fdr.DataReader('HSI') # Hang Seng
df = fdr.DataReader('N225') # Nikkei 225
df = fdr.DataReader('FTSE') # FTSE 100
df = fdr.DataReader('FCHI') # CAC 40
df = fdr.DataReader('GDAXI') # DAX

# Korean stock prices (Naver, full history since 1990)
df = fdr.DataReader('005930') # Samsung Electronics
df = fdr.DataReader('000660') # SK hynix
df = fdr.DataReader('068270') # Celltrion

# For older Korean stock data, use Yahoo Finance (2000 to today)
df = fdr.DataReader('YAHOO:005930.KS', '2000') # Samsung Electronics (.KS for KOSPI, .KQ for KOSDAQ)

# Close prices of several stocks at once
# Samsung Electronics (005930), SK hynix (000660), Kia (000270), Kakao (035720), KB Financial (105560)
df = fdr.DataReader('005930,000660,000270,035720,105560', '2020') # 2020 to today

# US stock prices
df = fdr.DataReader('AAPL', '2017') # Apple (AAPL), 2017-01-01 to today
df = fdr.DataReader('AMZN', '2017', '2019-12-31') # Amazon (AMZN), 2017 to 2019 (3 years)
df = fdr.DataReader('F', '1980-01-01', '2023-10-01') # Ford (F), about 40 years

# Close prices of several stocks at once
df = fdr.DataReader('AAPL, TSLA, AMZN', '2020') # Apple, Tesla, Amazon (2020 to today)

# Choosing a data source
df = fdr.DataReader('NAVER:000150', '2020-01-01') # Doosan (000150) from Naver Finance
df = fdr.DataReader('YAHOO:000150.KS', '2020-01-01') # Doosan (000150) from Yahoo Finance

# TSE (Tokyo Stock Exchange)
df = fdr.DataReader('TSE:7203', '2020-01-01') # Toyota Motor Corp (7203)
df = fdr.DataReader('TSE:9984', '2020-01-01') # SoftBank Group Corp (9984)

# HOSE (Ho Chi Minh Stock Exchange)
df = fdr.DataReader('HOSE:VCB', '2020-01-01') # Vietcombank (VCB)
df = fdr.DataReader('HOSE:VIC') # Vingroup (JSC)

# Commodity futures
df = fdr.DataReader('CL=F') # WTI crude oil (NYMEX)
df = fdr.DataReader('BZ=F') # Brent crude oil (NYMEX)
df = fdr.DataReader('NG=F') # Natural gas (NYMEX)
df = fdr.DataReader('GC=F') # Gold (COMEX)
df = fdr.DataReader('SI=F') # Silver (COMEX)
df = fdr.DataReader('HG=F') # Copper (COMEX)

# Korean domestic gold and average gasoline/diesel prices (Naver; close and change only)
df = fdr.DataReader('KRX:04020000') # KRX gold market, KRW/g (2014-03-24 to today; same as 'NAVER:M04020000')
df = fdr.DataReader('NAVER:OIL_GSL') # national average gasoline price, KRW/L (2008-04-15 to today)
df = fdr.DataReader('NAVER:OIL_LO') # national average diesel price, KRW/L (2008-04-15 to today)
df = fdr.DataReader('NAVER:OIL_GSL,OIL_LO') # gasoline and diesel close prices together

# Exchange rates: any pair of the supported currencies (major currencies such as KRW, USD, EUR, CNY, JPY, CHF, GBP, HKD, AUD)
df = fdr.DataReader('USD/KRW') # US dollar / Korean won
df = fdr.DataReader('USD/EUR') # US dollar / euro
df = fdr.DataReader('USD/CNY') # US dollar / Chinese yuan
df = fdr.DataReader('CNY/KRW') # Chinese yuan / Korean won
df = fdr.DataReader('EUR/CNY') # euro / Chinese yuan
df = fdr.DataReader('GBP/USD') # British pound / US dollar

# Cryptocurrencies (KRW, USD)
# ('COIN/CURRENCY', for coins available on Yahoo Finance. If a coin has the same code as a currency, use '-', as in 'MNT-USD')
df = fdr.DataReader('BTC/KRW') # Bitcoin / KRW
df = fdr.DataReader('ETH/KRW') # Ethereum / KRW
df = fdr.DataReader('BTC/USD') # Bitcoin / USD
df = fdr.DataReader('ETH/USD') # Ethereum / USD

# US Treasury yields (Yahoo Finance, from 1980)
df = fdr.DataReader('US5YT')   # 5-year US Treasury yield
df = fdr.DataReader('US10YT') # 10-year US Treasury yield
df = fdr.DataReader('US30YT') # 30-year US Treasury yield

# Government bond yields (Naver, about the last 3 years)
df = fdr.DataReader('KR10YT=RR') # Korea Treasury Bond, 10 years
df = fdr.DataReader('KR1YT=RR,KR3YT=RR,KR10YT=RR') # Korea 1, 3 and 10 years together
df = fdr.DataReader('US10YT=RR') # US Treasury, 10 years

# Stock listings
# KRX listed companies (price-oriented, stocks only), sorted by market cap
stocks = fdr.StockListing('KRX') # all KRX (KOSPI + KOSDAQ + KONEX)
stocks = fdr.StockListing('KOSPI') # KOSPI
stocks = fdr.StockListing('KOSDAQ') # KOSDAQ
stocks = fdr.StockListing('KONEX') # KONEX

## All KRX issues (description-oriented, stocks and funds)
stocks = fdr.StockListing('KRX-DESC') # all KRX
stocks = fdr.StockListing('KOSPI-DESC') # KOSPI
stocks = fdr.StockListing('KOSDAQ-DESC') # KOSDAQ
stocks = fdr.StockListing('KONEX-DESC') # KONEX

## Special KRX listings (delisted, administrative issues, market cap)
stocks = fdr.StockListing('KRX-DELISTING') # all delisted stocks
stocks = fdr.StockListing('KRX-ADMIN') # stocks under administrative supervision
stocks = fdr.StockListing('KRX-MARCAP') # market cap

## US market listings
stocks = fdr.StockListing('S&P500') # S&P 500
stocks = fdr.StockListing('NASDAQ') # NASDAQ
stocks = fdr.StockListing('NYSE') # NYSE

## Global market listings
stocks = fdr.StockListing('SSE') # Shanghai Stock Exchange
stocks = fdr.StockListing('SZSE') # Shenzhen Stock Exchange
stocks = fdr.StockListing('HKEX') # Hong Kong Exchanges
stocks = fdr.StockListing('TSE') # Tokyo Stock Exchange
stocks = fdr.StockListing('HOSE') # Ho Chi Minh Stock Exchange

## Korean ETFs
etfs = fdr.StockListing('ETF/KR') # all Korean ETFs

# FRED
df = fdr.DataReader('FRED:M2') # M2 money stock
df = fdr.DataReader('FRED:NASDAQCOM') # NASDAQ Composite
df = fdr.DataReader('FRED:T10Y2Y') # US 10-year minus 2-year Treasury spread (from 1980)

## US dollar index
df = fdr.DataReader('^NYICDX') # ICE U.S. Dollar Index (from 1980)

## Several FRED series at once
df = fdr.DataReader('FRED:M2,HSN1F,NASDAQCOM')  # M2, new home sales (HSN1F), NASDAQ Composite

# Bank of Korea ECOS (no API key needed)
## 'ECOS:<table code>/<item code>' (find the codes in the ECOS statistics search)
df = fdr.DataReader('ECOS:722Y001/0101000', '2020') # Bank of Korea base rate

## 100 key statistics ('ECOS-KEYSTAT:<key>')
keystat = fdr.SnapDataReader('ECOS/KEYSTAT/LIST') # the 100 key statistics and their keys
df = fdr.DataReader('ECOS-KEYSTAT:K051') # key statistic K051

## KRX index list and constituents
df = fdr.SnapDataReader('KRX/INDEX/LIST') # all KRX indices
df = fdr.SnapDataReader('KRX/INDEX/STOCK/1001') # KOSPI constituents

## Financial statements
fs = fdr.SnapDataReader('NAVER/FINSTATE/005930') # annual, main statements

fs = fdr.SnapDataReader('NAVER/FINSTATE-Y/005930') # annual, main (= 'NAVER/FINSTATE-2Y/005930')
fs = fdr.SnapDataReader('NAVER/FINSTATE-1Y/005930') # annual, K-IFRS separate
fs = fdr.SnapDataReader('NAVER/FINSTATE-2Y/005930') # annual, K-IFRS consolidated
fs = fdr.SnapDataReader('NAVER/FINSTATE-3Y/005930') # annual, K-GAAP separate
fs = fdr.SnapDataReader('NAVER/FINSTATE-4Y/005930') # annual, K-GAAP consolidated

fs = fdr.SnapDataReader('NAVER/FINSTATE-Q/005930') # quarterly, main (= 'NAVER/FINSTATE-2Q/005930')
fs = fdr.SnapDataReader('NAVER/FINSTATE-1Q/005930') # quarterly, K-IFRS separate
fs = fdr.SnapDataReader('NAVER/FINSTATE-2Q/005930') # quarterly, K-IFRS consolidated
fs = fdr.SnapDataReader('NAVER/FINSTATE-3Q/005930') # quarterly, K-GAAP separate
fs = fdr.SnapDataReader('NAVER/FINSTATE-4Q/005930') # quarterly, K-GAAP consolidated

## Choosing a data source
# Default (Naver, full history since 1990)
fdr.DataReader('000100') # no dates given
fdr.DataReader('000100', '2023') # 2023 to today
fdr.DataReader('000100', '2023', '2024') # 2023

# NAVER (full history since 1990)
fdr.DataReader('NAVER:000100') # full history since 1990
fdr.DataReader('NAVER:000100', '2023') # 2023 to today
fdr.DataReader('NAVER:000100', '2023', '2024') # 2023

# YAHOO (from 2000)
fdr.DataReader('YAHOO:000100.KS') # from 2000
fdr.DataReader('YAHOO:000100.KS', '2023') # 2023 to today
fdr.DataReader('YAHOO:000100.KS', '2023', '2024') # 2023
```

## KRX data and known limitations
* KRX data is requested directly from the [KRX Data Marketplace](https://data.krx.co.kr). No login or authentication is needed (KRX dropped the login requirement for statistics on 2026-12-25).
* **KRX's terms prohibit unauthorized collection, copying and distribution of its data by automated means, and KRX blocks an IP for one day when it detects bulk automated requests.** Check the terms and request only what you need.
  * Requests are sent one at a time, at least 0.5 seconds apart, but that does not guarantee you won't be blocked. Periods are split into 2-year requests, so longer periods send more requests. Set a start date, and save the data you have already fetched.
  * When access is restricted, a `KrxAccessRestrictedError` (a `ValueError`) is raised. Wait until the restriction ends, then request fewer symbols and shorter periods.
* In the `-DESC` listings, `Industry`, `Products`, `ListingDate`, `SettleMonth`, `Representative`, `HomePage` and `Region` come from [KIND](https://kind.krx.co.kr). KIND refuses connections from some environments, such as cloud servers. In that case a warning is shown and those columns are empty.
* `KRX:005930` and `KRX-DELISTING:036360` prices are unadjusted (splits are not reflected) and start on 1995-05-02. For adjusted prices, many symbols or long periods, use the default source (`005930`).
* The default source for Korean stock prices (Naver) covers the full history since 1990 (or since the listing date for stocks listed later). Naver index symbols such as `NAVER:KOSPI` cover only the latest 3,000 trading days.

## Using FinanceDataReader
* [Quick-Start](https://github.com/FinanceData/FinanceDataReader/wiki/Quick-Start)
* [Quick-Reference (Symbol List)](https://github.com/FinanceData/FinanceDataReader/wiki/Quick-Reference)
* [Release Notes](https://github.com/FinanceData/FinanceDataReader/wiki/Release-Notes)

## Tutorials (Korean)
* [Leading economic indicators from FRED](https://financedata.notion.site/FRED-FinanceDataReader-bfb0779c50254b138cb96416583130b9?pvs=4)
* [Prices of several stocks at once](https://financedata.notion.site/FinanceDataReader-d976a299889143519793bcc45e491a73?pvs=4)

## FinanceDataReader Notebooks (Korean)
* [Collecting S&P 500 prices and analyzing returns](https://nbviewer.jupyter.org/710b8f0a4bd9a8df91ae1be6c7e838b1)
* [Collecting and analyzing S&P 500 factor data](https://nbviewer.jupyter.org/35a1b0d5248bc9b09513e53be437ac42)

---
**2018-2026 [FinanceData.KR](https://financedata.github.io/)**
