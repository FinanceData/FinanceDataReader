import pytest

from FinanceDataReader.ecos import data as ecos


KEY_LIST = [
    {'key100statId': 'K051', 'key100statNm': '한국은행 기준금리', 'baseFreq': 'D'},
    {'key100statId': 'K270', 'key100statNm': '전산업 기업심리지수실적', 'baseFreq': 'M'},
]

DS = {
    'K051': {'dsId': '722Y001', 'dsItmId1': 'ACC_ITEM', 'dsItmVal1': '0101000'},
    'K270': {'dsId': '512Y014', 'dsItmId1': 'ACC_ITEM', 'dsItmVal1': 'AX000'},
}


@pytest.fixture
def ecos_api(monkeypatch):
    calls = []

    def request(trx_cd, data):
        calls.append(trx_cd)
        if trx_cd == 'OSUSC03R01':
            return {'data': {'dataList': KEY_LIST}}
        if trx_cd == 'OSUSC04R01':
            ds = DS.get(data['key100statId'], {})
            return {'data': {'dsId': ds.get('dsId'), 'dsItmId1': ds.get('dsItmId1'), 'dsItmVal1': ds.get('dsItmVal1'),
                             'dsItmId2': None, 'dsItmVal2': None, 'dsItmId3': None, 'dsItmVal3': None}}
        raise AssertionError(trx_cd)

    stat_calls = []

    def stat(stat_search_ds_list, start, end, freq='D'):
        stat_calls.append((stat_search_ds_list, freq))
        return 'df'

    key_list = ecos._ecos_keystat_list  # 테스트가 바꿔 끼워도 캐시를 비울 수 있게
    key_list.cache_clear()
    monkeypatch.setattr(ecos, '_ecos_request', request)
    monkeypatch.setattr(ecos, '_ecos_stat', stat)
    yield calls, stat_calls
    key_list.cache_clear()


def test_new_key_uses_frequency_from_ecos_list(ecos_api):
    calls, stat_calls = ecos_api

    assert ecos._ecos_keystat('K270', '2022-01-01', '2024-10-25') == 'df'

    (ds_list, freq), = stat_calls
    assert freq == 'M'
    assert ds_list[0]['dsId'] == '512Y014'


def test_retired_key_raises_clear_error(ecos_api):
    calls, stat_calls = ecos_api

    with pytest.raises(ValueError, match='K268'):
        ecos._ecos_keystat('K268', '2022-01-01', '2024-10-25')

    assert 'OSUSC04R01' not in calls
    assert stat_calls == []


def test_key_list_is_fetched_once(ecos_api):
    calls, _ = ecos_api

    ecos._ecos_keystat('K051', '2024-01-01', '2024-02-01')
    ecos._ecos_keystat('K270', '2024-01-01', '2024-02-01')

    assert calls.count('OSUSC03R01') == 1


def test_falls_back_to_builtin_list_when_ecos_list_fails(ecos_api, monkeypatch):
    _, stat_calls = ecos_api

    def broken_list():
        raise ConnectionError('ECOS down')

    monkeypatch.setattr(ecos, '_ecos_keystat_list', broken_list)

    ecos._ecos_keystat('K051', '2024-01-01', '2024-02-01')

    assert stat_calls[0][1] == 'D'


def test_key_without_table_raises(ecos_api, monkeypatch):
    KEY_LIST.append({'key100statId': 'K999', 'key100statNm': 'x', 'baseFreq': 'M'})
    try:
        with pytest.raises(ValueError, match='K999'):
            ecos._ecos_keystat('K999', '2024-01-01', '2024-02-01')
    finally:
        KEY_LIST.pop()
