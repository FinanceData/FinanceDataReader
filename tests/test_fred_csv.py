from types import SimpleNamespace
from unittest.mock import Mock

import pandas as pd
import pytest

import FinanceDataReader as fdr


def test_fred_csv_uses_downloaded_response(monkeypatch):
    response = SimpleNamespace(
        headers={'content-disposition': 'attachment; filename="DGS10.csv"'},
        content=b"observation_date,DGS10\n2023-01-13,3.49\n2023-01-16,.\n2023-01-17,3.53\n",
    )
    get = Mock(return_value=response)
    monkeypatch.setattr("requests.get", get)

    def unexpected_download(*args, **kwargs):
        pytest.fail("The FRED CSV was already downloaded by requests.get")

    monkeypatch.setattr("urllib.request.urlopen", unexpected_download)

    df = fdr.DataReader("FRED:DGS10", "2023-01-13", "2023-01-17")

    get.assert_called_once()
    assert df.index.name == "DATE"
    assert list(df.index) == list(pd.to_datetime(["2023-01-13", "2023-01-16", "2023-01-17"]))
    assert df["DGS10"].tolist() == [3.49, 3.49, 3.53]
