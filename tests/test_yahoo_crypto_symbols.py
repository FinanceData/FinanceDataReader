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
    ('AVAX/USD', 'AVAX-USD'), ('TRX/KRW', 'TRX-KRW'), ('1INCH/USD', '1INCH-USD'),
    ('BTC/EUR', 'BTC-EUR'), ('AVAX/EUR', 'AVAX-EUR'), ('ETH/BTC', 'ETH-BTC'), # USD, KRW 가 아니어도 같은 규칙
])
def test_any_coin_maps_to_yahoo_ticker(symbol, expected):
    assert _map_symbol(symbol, None) == expected


@pytest.mark.parametrize('symbol, expected', [
    ('EUR/USD', 'EURUSD=X'), ('KRW/USD', 'KRWUSD=X'), ('JPY/KRW', 'JPYKRW=X'),
    ('BTC-USD', 'BTC-USD'), ('MNT-USD', 'MNT-USD'), ('GBP-USD', 'GBP-USD'), # '-' 는 Yahoo 코인 심볼 그대로
    ('AAPL', 'AAPL'), ('BRK-B', 'BRK-B'), ('^GSPC', '^GSPC'),
])
def test_non_coin_symbols_unchanged(symbol, expected):
    assert _map_symbol(symbol, None) == expected


@pytest.mark.parametrize('base, quote, expected', [
    ('GBP', 'USD', 'GBPUSD=X'), ('HKD', 'KRW', 'HKDKRW=X'), ('EUR', 'USD', 'EURUSD=X'),
    ('USD', 'KRW', 'KRW=X'), ('USD', 'GBP', 'GBP=X'), ('JPY', 'KRW', 'JPYKRW=X'), ('MNT', 'USD', 'MNTUSD=X'), ('XAU', 'USD', 'XAUUSD=X'),
])
def test_currency_pairs_map_to_exchange_rates(base, quote, expected):
    assert _map_symbol(f'{base}/{quote}', None) == expected
