from urllib.parse import parse_qs, urlparse

import pandas as pd
import pytest

import FinanceDataReader as fdr
from FinanceDataReader.yahoo.data import YahooDailyReader


COLUMNS = ['Open', 'High', 'Low', 'Close', 'Volume', 'Adj Close']


def chart_response(timestamps, rows):
    fields = ['open', 'high', 'low', 'close', 'volume', 'adjclose']
    values = dict(zip(fields, zip(*rows)))
    values = {key: list(value) for key, value in values.items()}
    return {
        'chart': {
            'result': [{
                'timestamp': [int(pd.Timestamp(value, tz='UTC').timestamp())
                              for value in timestamps],
                'indicators': {
                    'quote': [{key: values[key] for key in fields[:-1]}],
                    'adjclose': [{'adjclose': values['adjclose']}],
                },
            }],
            'error': None,
        },
    }


def assert_request_covers(url, start, end):
    # The request window must cover the whole start..end days (UTC); its exact padding is
    # checked in test_yahoo_date_range.py.
    query = parse_qs(urlparse(url).query)
    assert int(query['period1'][0]) <= pd.Timestamp(start, tz='UTC').timestamp()
    assert int(query['period2'][0]) >= (pd.Timestamp(end, tz='UTC') + pd.Timedelta(days=1)).timestamp()
    assert query['interval'] == ['1d']


def mock_charts(monkeypatch, responses):
    requested = []

    def get(url, headers):
        requested.append(url)
        symbol = urlparse(url).path.rsplit('/', 1)[-1]
        response = responses[symbol]

        class Response:
            def raise_for_status(self):
                pass

            def json(self):
                return response

        return Response()

    monkeypatch.setattr('FinanceDataReader.yahoo.data.requests.get', get)
    return requested


def test_single_day_uses_exchange_date_before_filtering(monkeypatch):
    # The Monday and Tuesday opens in Sydney are Sunday and Monday in UTC.
    response = chart_response(
        ['2025-01-05 23:00:00', '2025-01-06 23:00:00'],
        [[156, 157, 155, 156.02, 100, 156.02],
         [157, 158, 156, 157.11, 200, 157.11]],
    )
    response['chart']['result'][0]['meta'] = {'exchangeTimezoneName': 'Australia/Sydney'}
    mock_charts(monkeypatch, {'CBA.AX': response})

    result = fdr.DataReader('YAHOO:CBA.AX', '2025-01-06', '2025-01-06')

    assert result.index.tolist() == [pd.Timestamp('2025-01-06')]
    assert result['Close'].tolist() == [156.02]


def test_duplicate_bars_across_utc_midnight_share_an_exchange_date(monkeypatch):
    response = chart_response(
        ['2025-01-05 23:00:00', '2025-01-06 05:00:00'],
        [[156, 157, 155, 156, 100, 156],
         [156, 157, 155, 156.02, 200, 156.02]],
    )
    response['chart']['result'][0]['meta'] = {'exchangeTimezoneName': 'Australia/Sydney'}
    mock_charts(monkeypatch, {'CBA.AX': response})

    result = YahooDailyReader('CBA.AX', '2025-01-05', '2025-01-06').read()

    assert result.index.tolist() == [pd.Timestamp('2025-01-06')]
    assert result['Volume'].tolist() == [200]


def test_unknown_exchange_timezone_keeps_utc_date(monkeypatch):
    response = chart_response(['2025-01-06 23:00:00'], [[1, 1, 1, 1, 100, 1]])
    response['chart']['result'][0]['meta'] = {'exchangeTimezoneName': 'Unknown/Exchange'}
    mock_charts(monkeypatch, {'TEST': response})

    result = YahooDailyReader('TEST', '2025-01-06', '2025-01-06').read()

    assert result.index.tolist() == [pd.Timestamp('2025-01-06')]


@pytest.mark.parametrize('last_timestamp', [
    '2026-03-20 20:00:00',
    '2026-03-20 13:30:00',
])
def test_yahoo_daily_retains_last_row_for_duplicate_date(monkeypatch, last_timestamp):
    rows = [
        [21871.039062, 22187.060547, 21851.050781, 22090.689453,
         8547870000, 22090.689453],
        [21989.330078, 21997.089844, 21522.750000, 21647.609375,
         11743490000, 21647.609375],
        [21989.332031, 21997.089844, 21522.750000, 21647.611328,
         10441715000, 21647.611328],
    ]
    response = chart_response([
        '2026-03-19 13:30:00', '2026-03-20 13:30:00', last_timestamp,
    ], rows)
    mock_charts(monkeypatch, {'^IXIC': response})

    actual = YahooDailyReader('^IXIC', '2026-03-19', '2026-03-21').read()
    expected = pd.DataFrame([rows[0], rows[2]], columns=COLUMNS,
                            index=pd.to_datetime(['2026-03-19', '2026-03-20']))
    pd.testing.assert_frame_equal(actual, expected, check_index_type=False)
    assert actual.index.is_unique


def test_yahoo_multiple_symbols_align_duplicate_dates(monkeypatch):
    mock_charts(monkeypatch, {
        'AAPL': chart_response([
            '2026-03-19 13:30:00', '2026-03-20 13:30:00', '2026-03-20 20:00:00',
        ], [[1, 2, 0, 1, 10, 1], [2, 3, 1, 2, 20, 2], [3, 4, 2, 3, 30, 3]]),
        'MSFT': chart_response([
            '2026-03-20 13:30:00', '2026-03-23 13:30:00',
        ], [[5, 6, 4, 5, 50, 5], [6, 7, 5, 6, 60, 6]]),
    })

    actual = fdr.DataReader('YAHOO:AAPL,MSFT', '2026-03-19', '2026-03-24')
    expected = pd.DataFrame({'AAPL': [1.0, 3.0, float('nan')],
                             'MSFT': [float('nan'), 5.0, 6.0]},
                            index=pd.to_datetime(['2026-03-19', '2026-03-20', '2026-03-23']))
    pd.testing.assert_frame_equal(actual, expected, check_index_type=False, check_freq=False)
    assert actual.index.is_unique
    assert actual.attrs == {'exchange': '', 'source': 'YAHOO', 'data': 'PRICE'}


def test_yahoo_unique_dates_and_request_bounds_are_preserved(monkeypatch):
    rows = [[1, 2, 0, 1, 10, 1], [2, 3, 1, 2, 20, 2]]
    requested = mock_charts(monkeypatch, {
        'AAPL': chart_response(['2026-03-19 13:30:00', '2026-03-20 13:30:00'], rows),
    })

    actual = YahooDailyReader('AAPL', '2026-03-19', '2026-03-21').read()
    expected = pd.DataFrame(rows, columns=COLUMNS,
                            index=pd.to_datetime(['2026-03-19', '2026-03-20']))
    pd.testing.assert_frame_equal(actual, expected, check_index_type=False)
    assert_request_covers(requested[0], '2026-03-19', '2026-03-21')


def test_yahoo_single_day_request_keeps_next_day_end_boundary(monkeypatch):
    rows = [[2, 3, 1, 2, 20, 2], [3, 4, 2, 3, 30, 3]]
    requested = mock_charts(monkeypatch, {
        'AAPL': chart_response(['2026-03-20 13:30:00', '2026-03-20 20:00:00'], rows),
    })

    actual = YahooDailyReader('AAPL', '2026-03-20', '2026-03-20').read()
    expected = pd.DataFrame([rows[-1]], columns=COLUMNS,
                            index=pd.to_datetime(['2026-03-20']))
    pd.testing.assert_frame_equal(actual, expected, check_index_type=False)
    assert_request_covers(requested[0], '2026-03-20', '2026-03-20')


@pytest.mark.parametrize('first,last,expected', [
    ([1, 2, 0, 1, 10, 1], [None] * 6, [1, 2, 0, 1, 10, 1]),
    ([None] * 6, [1, 2, 0, 1, 10, 1], [1, 2, 0, 1, 10, 1]),
    ([1, 2, 0, 1, 10, 1], [2, None, None, 2, None, None],
     [2, None, None, 2, None, None]),
    ([None] * 6, [None] * 6, [None] * 6),
    ([None, None, None, None, 0, None], [None] * 6,
     [None, None, None, None, 0, None]),
])
def test_yahoo_blank_duplicate_does_not_replace_data(monkeypatch, first, last, expected):
    adjacent = [9, 10, 8, 9, 90, 9]
    empty = [None] * 6
    mock_charts(monkeypatch, {
        'AAPL': chart_response([
            '2026-03-18 13:30:00', '2026-03-19 13:30:00',
            '2026-03-20 13:30:00', '2026-03-20 20:00:00',
            '2026-03-21 13:30:00', '2026-03-22 13:30:00',
        ], [adjacent, adjacent, first, last, empty, adjacent]),
    })

    actual = YahooDailyReader('AAPL', '2026-03-19', '2026-03-21').read()

    expected = pd.DataFrame([adjacent, expected, empty], columns=COLUMNS,
                            index=pd.to_datetime(['2026-03-19', '2026-03-20', '2026-03-21']))
    pd.testing.assert_frame_equal(actual, expected, check_index_type=False)
