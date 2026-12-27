import json

import pandas as pd
import pytest

import FinanceDataReader as fdr
from FinanceDataReader.krx import _http


def assert_legacy_name_still_readable(result):
    # Only 'ChangesRatio' is a column; the old misspelled name still reads it (with a FutureWarning)
    assert "ChagesRatio" not in result.columns
    assert list(result.columns).count("ChangesRatio") == 1

    with pytest.warns(FutureWarning, match="ChagesRatio"):
        legacy = result["ChagesRatio"]
    pd.testing.assert_series_equal(legacy, result["ChangesRatio"])

    with pytest.warns(FutureWarning, match="ChagesRatio"):
        legacy_cols = result[["Code", "ChagesRatio"]]
    pd.testing.assert_frame_equal(legacy_cols, result[["Code", "ChangesRatio"]], check_frame_type=False)

    with pytest.warns(FutureWarning, match="ChagesRatio"):
        legacy_attr = result.ChagesRatio
    pd.testing.assert_series_equal(legacy_attr, result["ChangesRatio"])


def mock_krx(monkeypatch, rows):
    """rows: (code, ChangesRatio, MKT_ID)"""
    class Response:
        status_code = 200

        def __init__(self, body):
            self.text = json.dumps(body)

        def json(self):
            return json.loads(self.text)

    def request(method, url, data=None, **kwargs):
        if method == "GET":
            return Response({"result": {"output": [{"max_work_dt": "20260329"}]}})
        output = [{
            "ISU_SRT_CD": code, "ISU_CD": f"KR7{code}003", "ISU_ABBRV": code, "MKT_NM": "KOSPI", "SECT_TP_NM": "",
            "TDD_CLSPRC": "70,000", "FLUC_TP_CD": "1", "CMPPREVDD_PRC": "100", "FLUC_RT": ratio,
            "TDD_OPNPRC": "69,900", "TDD_HGPRC": "70,500", "TDD_LWPRC": "69,500", "ACC_TRDVOL": "123",
            "ACC_TRDVAL": "8,610,000", "MKTCAP": str(1000 - i), "LIST_SHRS": "1,000", "MKT_ID": market_id,
        } for i, (code, ratio, market_id) in enumerate(rows) if data["mktId"] in ("ALL", market_id)]
        return Response({"OutBlock_1": output})

    monkeypatch.setattr(_http.requests, "request", request)


def test_krx_stock_listing_uses_correct_change_ratio_column(monkeypatch):
    mock_krx(monkeypatch, [("005930", "0.14", "STK")])

    result = fdr.StockListing("KRX")

    assert list(result.columns) == ["Code", "ISU_CD", "Name", "Market", "Dept", "Close", "ChangeCode", "Changes", "ChangesRatio",
                                    "Open", "High", "Low", "Volume", "Amount", "Marcap", "Stocks", "MarketId"]
    assert result.attrs == {"exchange": "KRX", "source": "KRX", "data": "LISTINGS"}
    assert result["Close"].tolist() == [70000]
    assert pd.isna(result["Dept"][0])
    assert_legacy_name_still_readable(result)


def test_krx_stock_listing_of_one_market(monkeypatch):
    mock_krx(monkeypatch, [("005930", "0.14", "STK"), ("091990", "-1.2", "KSQ")])

    result = fdr.StockListing("KOSPI")

    assert list(result["Code"]) == ["005930"]
    assert_legacy_name_still_readable(result)


def test_legacy_name_survives_further_dataframe_operations(monkeypatch):
    mock_krx(monkeypatch, [("005930", "0.14", "STK"), ("000660", "-1.2", "STK"), ("091990", "3.5", "KSQ")])

    df = fdr.StockListing("KRX")
    filtered = df[df["MarketId"] == "STK"].sort_values("Code").head(2)

    with pytest.warns(FutureWarning):
        assert list(filtered["ChagesRatio"]) == [-1.2, 0.14]


def test_correct_name_does_not_warn(monkeypatch, recwarn):
    mock_krx(monkeypatch, [("005930", "0.14", "STK")])

    result = fdr.StockListing("KRX")
    result["ChangesRatio"]
    result[["Code", "ChangesRatio"]]

    assert not [w for w in recwarn if issubclass(w.category, FutureWarning)]
