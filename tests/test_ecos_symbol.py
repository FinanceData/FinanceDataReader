import pytest

import FinanceDataReader as fdr
from FinanceDataReader.ecos import data as ecos


TABLES = {
    '722Y001': {'items': ['ACC_ITEM'], 'freq': 'D'},
    '901Y032': {'items': ['ACC_ITEM', 'GUBUN_CD'], 'freq': 'M'},
}


@pytest.fixture
def ecos_api(monkeypatch):
    stat_calls = []

    def request(trx_cd, data):
        if trx_cd == 'OSUUA01R02':
            table = TABLES.get(data['dsId'], {'items': []})
            return {'data': {'statClfItmList': [{'statItmId': i} for i in table['items']]}}
        if trx_cd == 'OSUUA01R04':
            table = TABLES[data['dsIdList'][0]]
            return {'data': {'dsUseFreqList': [
                {'dsUseFreq': 'A', 'baseFreqYn': 'N'},
                {'dsUseFreq': table['freq'], 'baseFreqYn': 'Y'},
            ]}}
        raise AssertionError(trx_cd)

    def stat(stat_search_ds_list, start, end, freq='D'):
        stat_calls.append((stat_search_ds_list, freq))
        import pandas as pd
        return pd.DataFrame({'x': [1.0]})

    monkeypatch.setattr(ecos, '_ecos_request', request)
    monkeypatch.setattr(ecos, '_ecos_stat', stat)
    return stat_calls


def test_symbol_is_sent_as_table_and_item(ecos_api):
    fdr.DataReader('ECOS:722Y001/0101000', '2023-01-01', '2024-01-01')

    (ds_list, freq), = ecos_api
    assert ds_list == [{'dsId': '722Y001', 'dsItmId1': 'ACC_ITEM', 'dsItmVal1': '0101000'}]
    assert freq == 'D'


def test_two_item_table_uses_its_item_ids_and_base_frequency(ecos_api):
    fdr.DataReader('ECOS:901Y032/I11AC/2', '2026-01-01')

    (ds_list, freq), = ecos_api
    assert ds_list == [{'dsId': '901Y032', 'dsItmId1': 'ACC_ITEM', 'dsItmVal1': 'I11AC',
                        'dsItmId2': 'GUBUN_CD', 'dsItmVal2': '2'}]
    assert freq == 'M'


def test_multiple_series_in_one_request(ecos_api):
    fdr.DataReader('ECOS:722Y001/0101000,901Y032/I11AC/2', '2026-01-01')

    (ds_list, freq), = ecos_api
    assert [ds['dsId'] for ds in ds_list] == ['722Y001', '901Y032']
    assert freq == 'D'  # 첫 통계 기준


@pytest.mark.parametrize('symbol, message', [
    ('ECOS:722Y001', '형식'),
    ('ECOS:XXXX/1', 'XXXX'),
    ('ECOS:722Y001/0101000/9', '항목은 1개'),
])
def test_invalid_symbols_raise(ecos_api, symbol, message):
    with pytest.raises(ValueError, match=message):
        fdr.DataReader(symbol)
    assert ecos_api == []
