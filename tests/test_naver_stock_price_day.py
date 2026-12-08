import pandas as pd
import pytest

from FinanceDataReader.naver import snap

# Shape of fchart.stock.naver.com/sise.nhn?timeframe=day responses: date|open|high|low|close|volume
CHART = """<?xml version="1.0" encoding="EUC-KR" ?>
<protocol>
<chartdata symbol="005930" name="삼성전자" count="4" timeframe="day" precision="0" origintime="20141204">
<item data="20261203|196000|201500|195500|201000|14065306" />
<item data="20261204|200000|200500|188000|188800|26210588" />
<item data="20261207|193000|193700|183100|186100|15903784" />
<item data="20261208|180500|186500|180300|185300|7942664" />
</chartdata>
</protocol>
"""


@pytest.fixture
def chart(monkeypatch):
    requested = []

    def get(url, *args, **kwargs):
        requested.append(url)

        class Response:
            text = CHART

        return Response()

    monkeypatch.setattr(snap.requests, "get", get)
    return requested


def test_stock_price_day_defaults_return_all_rows(chart):
    df = snap.stock_price_day("005930")

    assert chart[0].endswith("symbol=005930")
    assert list(df.columns) == ["Open", "High", "Low", "Close", "Volume", "Change"]
    assert list(df.index) == list(pd.to_datetime(["2026-12-03", "2026-12-04", "2026-12-07", "2026-12-08"]))
    assert df.loc["2026-12-07", "Close"] == 186100
    assert df.loc["2026-12-08", "Change"] == pytest.approx(185300 / 186100 - 1)


@pytest.mark.parametrize("start, end", [
    ("2026-12-04", "2026-12-07"),
    ("20261204", "20261207"),
    (pd.Timestamp("2026-12-04"), pd.Timestamp("2026-12-07")),
])
def test_stock_price_day_filters_inclusive_range(chart, start, end):
    df = snap.stock_price_day("005930", start, end)

    assert list(df.index) == list(pd.to_datetime(["2026-12-04", "2026-12-07"]))
    # Change is computed before filtering, so the first row in range keeps its value
    assert df.loc["2026-12-04", "Change"] == pytest.approx(188800 / 201000 - 1)


def test_stock_price_day_open_ended_ranges(chart):
    assert list(snap.stock_price_day("005930", start="2026-12-07").index) == list(pd.to_datetime(["2026-12-07", "2026-12-08"]))
    assert list(snap.stock_price_day("005930", end="2026-12-03").index) == [pd.Timestamp("2026-12-03")]
