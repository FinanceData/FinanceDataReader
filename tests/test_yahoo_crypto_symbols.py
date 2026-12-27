import pytest

from FinanceDataReader.yahoo.data import _map_symbol


def test_crypto_pairs_map_to_yahoo_tickers():
    # 'COIN/CUR' -> Yahoo's 'COIN-CUR' (e.g. BTC-USD, XNO-KRW)
    assert _map_symbol('BTC/USD', None) == 'BTC-USD'
    assert _map_symbol('ETH/KRW', None) == 'ETH-KRW'
    assert _map_symbol('XNO/USD', None) == 'XNO-USD'
    assert _map_symbol('XNO/KRW', None) == 'XNO-KRW'


def test_currency_pairs_unchanged():
    assert _map_symbol('USD/KRW', None) == 'KRW=X'
    assert _map_symbol('EUR/CNY', None) == 'EURCNY=X'


@pytest.mark.parametrize('symbol, expected', [
    ('AVAX/USD', 'AVAX-USD'), ('TRX/KRW', 'TRX-KRW'), ('1INCH/USD', '1INCH-USD'), # 목록에 없는 코인
    ('BTC/EUR', 'BTC-EUR'), # 목록에 있는 코인은 다른 통화도 이전처럼 변환
])
def test_any_coin_maps_to_yahoo_ticker(symbol, expected):
    assert _map_symbol(symbol, None) == expected


@pytest.mark.parametrize('symbol, expected', [
    ('EUR/USD', 'EURUSD=X'), ('KRW/USD', 'KRWUSD=X'), ('JPY/KRW', 'JPYKRW=X'),
    ('XAU/USD', 'XAU/USD'), # 귀금속은 코인으로 바꾸지 않는다
    ('BTC-USD', 'BTC-USD'), ('MNT-USD', 'MNT-USD'), ('GBP-USD', 'GBP-USD'), # '-' 는 Yahoo 코인 심볼 그대로
    ('AVAX/EUR', 'AVAX/EUR'), ('AAPL', 'AAPL'), ('BRK-B', 'BRK-B'), ('^GSPC', '^GSPC'),
])
def test_non_coin_symbols_unchanged(symbol, expected):
    assert _map_symbol(symbol, None) == expected


@pytest.mark.parametrize('base, quote, expected', [
    ('GBP', 'USD', 'GBPUSD=X'), ('HKD', 'KRW', 'HKDKRW=X'), ('EUR', 'USD', 'EURUSD=X'),
    ('USD', 'KRW', 'KRW=X'), ('USD', 'GBP', 'GBP=X'), ('JPY', 'KRW', 'JPYKRW=X'), ('MNT', 'USD', 'MNTUSD=X'),
])
def test_currency_pairs_map_to_exchange_rates(base, quote, expected):
    assert _map_symbol(f'{base}/{quote}', None) == expected
