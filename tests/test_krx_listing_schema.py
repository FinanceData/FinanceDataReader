import json

import pandas as pd
import pytest

import FinanceDataReader as fdr
from FinanceDataReader.krx import listing as krx_listing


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


def mock_cache(monkeypatch, cached_listing):
    class Response:
        text = json.dumps({"result": {"output": [{"max_work_dt": "20260329"}]}})

    monkeypatch.setattr(krx_listing.requests, "get", lambda *args, **kwargs: Response())
    monkeypatch.setattr(
        krx_listing.pd, "read_csv", lambda *args, **kwargs: cached_listing.copy()
    )


def test_krx_stock_listing_uses_correct_change_ratio_column(monkeypatch):
    mock_cache(monkeypatch, pd.DataFrame(
        {
            "Code": ["005930"],
            "Name": ["Samsung"],
            "ChagesRatio": [0.14],
            "MarketId": ["STK"],
        }
    ))

    result = fdr.StockListing("KRX")

    assert list(result.columns) == ["Code", "Name", "ChangesRatio", "MarketId"]
    assert result.attrs == {"exchange": "KRX", "source": "KRX", "data": "LISTINGS"}
    assert_legacy_name_still_readable(result)


def test_krx_stock_listing_when_cache_already_uses_correct_name(monkeypatch):
    mock_cache(monkeypatch, pd.DataFrame(
        {
            "Code": ["005930", "091990"],
            "ChangesRatio": [0.14, -1.2],
            "MarketId": ["STK", "KSQ"],
        }
    ))

    result = fdr.StockListing("KOSPI")

    assert list(result.columns) == ["Code", "ChangesRatio", "MarketId"]
    assert list(result["Code"]) == ["005930"]
    assert_legacy_name_still_readable(result)


def test_legacy_name_survives_further_dataframe_operations(monkeypatch):
    mock_cache(monkeypatch, pd.DataFrame(
        {
            "Code": ["005930", "000660", "091990"],
            "ChagesRatio": [0.14, -1.2, 3.5],
            "MarketId": ["STK", "STK", "KSQ"],
        }
    ))

    df = fdr.StockListing("KRX")
    filtered = df[df["MarketId"] == "STK"].sort_values("Code").head(2)

    with pytest.warns(FutureWarning):
        assert list(filtered["ChagesRatio"]) == [-1.2, 0.14]


def test_correct_name_does_not_warn(monkeypatch, recwarn):
    mock_cache(monkeypatch, pd.DataFrame({"Code": ["005930"], "ChagesRatio": [0.14], "MarketId": ["STK"]}))

    result = fdr.StockListing("KRX")
    result["ChangesRatio"]
    result[["Code", "ChangesRatio"]]

    assert not [w for w in recwarn if issubclass(w.category, FutureWarning)]


def test_krx_live_listing_uses_correct_change_ratio_column(monkeypatch):
    class Response:
        def __init__(self, text):
            self.text = text

    metadata = json.dumps({"result": {"output": [{"max_work_dt": "20260329"}]}})
    row = {
        "ISU_SRT_CD": "005930",
        "ISU_ABBRV": "Samsung",
        "TDD_CLSPRC": "70000",
        "SECT_TP_NM": "Electronics",
        "FLUC_TP_CD": "1",
        "CMPPREVDD_PRC": "100",
        "FLUC_RT": "0.14",
        "ACC_TRDVOL": "123",
        "ACC_TRDVAL": "8610000",
        "TDD_OPNPRC": "69900",
        "TDD_HGPRC": "70500",
        "TDD_LWPRC": "69500",
        "MKTCAP": "1000000",
        "LIST_SHRS": "1000",
        "MKT_NM": "KOSPI",
        "MKT_ID": "STK",
    }

    def fake_get(*args, **kwargs):
        return Response(metadata)

    def fake_post(*args, **kwargs):
        return Response(json.dumps({"OutBlock_1": [row]}))

    monkeypatch.setattr(krx_listing.requests, "get", fake_get)
    monkeypatch.setattr(krx_listing.requests, "post", fake_post)

    result = krx_listing.KrxMarcapListing("KRX").read()

    assert "ChangesRatio" in result.columns
    assert_legacy_name_still_readable(result)
