# Yahoo 일봉 날짜 범위 테스트 (네트워크 없이 Yahoo chart API 응답을 흉내 냄)
# https://github.com/FinanceData/FinanceDataReader/issues/280 (문제 2: 종료일 미포함)

import calendar
import os
import time
from datetime import datetime
from urllib.parse import parse_qs, urlparse

import pandas as pd
import pytest

from FinanceDataReader.yahoo import data as yahoo


def _bars(dates, hhmm):
    """거래일 목록 → 그 날짜 hh:mm(UTC) 의 Unix 시각 (Yahoo 일봉 timestamp 는 개장 시각)"""
    h, m = hhmm
    return [calendar.timegm(datetime(*d, h, m).timetuple()) for d in dates]


# 실제 Yahoo 응답의 시각: AAPL 은 14:30 UTC, ^KS11 은 00:00 UTC
US_BARS = _bars([(2026, 12, d) for d in (1, 2, 3, 4, 7, 8)], (14, 30))
KR_BARS = _bars([(2026, 12, d) for d in (1, 2, 3, 4, 7, 8)], (0, 0))


class FakeYahoo:
    """period1 <= t < period2 인 봉만 돌려주는 Yahoo chart API 흉내"""

    def __init__(self, bars):
        self.bars = bars
        self.urls = []

    def __call__(self, url, headers=None, **kwargs):
        self.urls.append(url)
        q = parse_qs(urlparse(url).query)
        p1, p2 = int(q["period1"][0]), int(q["period2"][0])
        ts = [t for t in self.bars if p1 <= t < p2]
        n = len(ts)
        quote = {k: [1.0] * n for k in ("open", "high", "low", "close")}
        quote["volume"] = [100] * n
        jo = {"chart": {"result": [{"timestamp": ts,
                                    "indicators": {"quote": [quote], "adjclose": [{"adjclose": [1.0] * n}]}}]}}

        class R:
            def raise_for_status(self):
                pass

            def json(self):
                return jo

        return R()


@pytest.fixture(params=["UTC", "Asia/Seoul", "America/New_York"])
def local_tz(request):
    """결과가 컴퓨터 시간대와 무관해야 함"""
    if not hasattr(time, "tzset"):
        # Windows 에는 time.tzset() 이 없어 시간대를 바꿀 수 없음: 현재 컴퓨터 시간대로 한 번만 확인
        if request.param != "UTC":
            pytest.skip("time.tzset() is not available on this platform")
        yield None
        return
    old = os.environ.get("TZ")
    os.environ["TZ"] = request.param
    time.tzset()
    yield request.param
    if old is None:
        del os.environ["TZ"]
    else:
        os.environ["TZ"] = old
    time.tzset()


def _dates(df):
    return [d.strftime("%Y-%m-%d") for d in df.index]


@pytest.mark.parametrize("bars", [US_BARS, KR_BARS], ids=["us", "kr"])
def test_start_and_end_dates_are_inclusive(monkeypatch, local_tz, bars):
    monkeypatch.setattr(yahoo.requests, "get", FakeYahoo(bars))
    df = yahoo.YahooDailyReader("AAPL", "2026-12-02", "2026-12-04").read()
    assert _dates(df) == ["2026-12-02", "2026-12-03", "2026-12-04"]


@pytest.mark.parametrize("bars", [US_BARS, KR_BARS], ids=["us", "kr"])
def test_single_day(monkeypatch, local_tz, bars):
    monkeypatch.setattr(yahoo.requests, "get", FakeYahoo(bars))
    df = yahoo.YahooDailyReader("AAPL", "2026-12-03", "2026-12-03").read()
    assert _dates(df) == ["2026-12-03"]


def test_end_on_weekend_and_columns(monkeypatch, local_tz):
    monkeypatch.setattr(yahoo.requests, "get", FakeYahoo(US_BARS))
    df = yahoo.YahooDailyReader("AAPL", "2026-12-04", "2026-12-06").read()
    assert _dates(df) == ["2026-12-04"]
    assert list(df.columns) == ["Open", "High", "Low", "Close", "Volume", "Adj Close"]


def test_multiple_symbols_inclusive(monkeypatch, local_tz):
    monkeypatch.setattr(yahoo.requests, "get", FakeYahoo(US_BARS))
    df = yahoo.YahooDailyReader("AAPL,MSFT", "2026-12-02", "2026-12-04").read()
    assert _dates(df) == ["2026-12-02", "2026-12-03", "2026-12-04"]
    assert list(df.columns) == ["AAPL", "MSFT"]


def test_period_is_utc_and_padded(local_tz):
    p1, p2 = yahoo._yahoo_period(pd.Timestamp("2026-12-02"), pd.Timestamp("2026-12-04 15:30"))
    assert p1 == calendar.timegm(datetime(2026, 12, 1).timetuple())
    assert p2 == calendar.timegm(datetime(2026, 12, 6).timetuple())
