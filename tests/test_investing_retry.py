import pandas as pd
import pytest
import requests

from FinanceDataReader.investing import data as investing_data


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload
        self.text = ''

    def json(self):
        return self._payload


def _sample_payload():
    return {
        'data': [
            {
                'screen_data': {
                    'data': [
                        {
                            'date': 1672704000,  # 2023-01-03
                            'price': '1,839.00',
                            'open': '1,829.00',
                            'high': '1,850.00',
                            'low': '1,825.00',
                            'vol': '1.2K',
                            'perc_chg': '+0.50%',
                        }
                    ]
                }
            }
        ]
    }


def test_read_stops_retrying_after_first_success(monkeypatch):
    calls = []

    def fake_get(url, headers=None, timeout=None):
        calls.append(url)
        return _FakeResponse(_sample_payload())

    reader = investing_data.InvestingDailyReader('GOLD', '2023-01-03', '2023-01-03')
    monkeypatch.setattr(reader, '_get_currid_investing', lambda symbol, exchange=None: 8830)
    monkeypatch.setattr(investing_data.requests, 'get', fake_get)

    df = reader.read()

    assert len(calls) == 1
    assert len(df) == 1
    assert df.iloc[0]['Close'] == 1839.0


def test_read_retries_timeout_and_succeeds(monkeypatch):
    attempts = []

    def fake_get(url, headers=None, timeout=None):
        attempts.append(url)
        if len(attempts) == 1:
            raise requests.exceptions.Timeout('timed out')
        return _FakeResponse(_sample_payload())

    reader = investing_data.InvestingDailyReader('GOLD', '2023-01-03', '2023-01-03')
    monkeypatch.setattr(reader, '_get_currid_investing', lambda symbol, exchange=None: 8830)
    monkeypatch.setattr(investing_data.requests, 'get', fake_get)
    monkeypatch.setattr(investing_data.time, 'sleep', lambda _: None)

    df = reader.read()

    assert len(attempts) == 2
    assert len(df) == 1


def test_read_raises_timeout_after_all_retries_fail(monkeypatch):
    attempts = []
    sleeps = []

    def fake_get(url, headers=None, timeout=None):
        attempts.append(url)
        raise requests.exceptions.Timeout('timed out')

    reader = investing_data.InvestingDailyReader('GOLD', '2023-01-03', '2023-01-03')
    monkeypatch.setattr(reader, '_get_currid_investing', lambda symbol, exchange=None: 8830)
    monkeypatch.setattr(investing_data.requests, 'get', fake_get)
    monkeypatch.setattr(investing_data.time, 'sleep', lambda s: sleeps.append(s))

    with pytest.raises(requests.exceptions.Timeout):
        reader.read()

    assert len(attempts) == 5
    assert len(sleeps) == 4
