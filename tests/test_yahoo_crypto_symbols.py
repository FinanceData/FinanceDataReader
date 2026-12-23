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
