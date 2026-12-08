from urllib.parse import urlparse

import pytest
import requests

from FinanceDataReader.naver import snap

KEYS = [
    '회사개요', '시가총액', '상장주식수',
    '외국인한도주식수', '외국인보유주식수', '외국인소진율',
    '목표주가', '최고52주', '최저52주',
    'PER', 'EPS', '추정PER', '추정EPS', 'PBR', 'BPS', '배당수익률',
    '동일업종_PER', '동일업종_등락률',
    '자사주_보유지분', '자사주_주식수',
]

# Trimmed shapes of the stock.naver.com APIs (values are strings)
PRICE = {"itemcode": "005930", "listedStockCnt": "5846278608", "frgnHoldCnt": "2689370741",
         "marketSum": "1086823200000000", "eps": "31809.0", "per": "5.84", "dividendRate": "3.188",
         "week52HighPrice": "374500", "week52LowPrice": "102700"}
SNAPSHOT = {"itemCode": "005930", "krx": {"foreignHoldRatio": "46.0", "foreignExhaustionRatio": "46.00",
                                          "highPriceOf52Weeks": "374500", "lowPriceOf52Weeks": "102700"},
            "nxt": {"highPriceOf52Weeks": "380000"}}
CONSENSUS = {"itemCode": "005930", "targetPriceMean": "462857.00000"}
PROFILE = {"itemCode": "005930", "industryCode": "278", "stockEndType": "stock"}
INDUSTRIES = {"hasNext": False, "cursor": None, "items": [
    {"code": "304", "name": "철강", "changeRate": "7.09"},
    {"code": "278", "name": "반도체와반도체장비", "changeRate": "0.92"},
]}

# Trimmed navercomp.wisereport.co.kr c1010001 page
WISEREPORT = """<html><body>
<table><tr><td class="cmp-table-cell td0101">삼성전자 005930 KOSPI : 코스피 전기·전자</td></tr>
<tr><td class="cmp-table-cell"><dl><dt>EPS <b>31,809</b></dt><dt>BPS <b>92,903</b></dt><dt>PER <b>5.83</b></dt>
<dt>업종PER <b>4.84</b></dt><dt>PBR <b>2.00</b></dt><dt>현금배당수익률 <b>0.90%</b></dt></dl></td></tr></table>
<div class="cmp_comment"><ul class="dot_cmp"><li>동사는 1969년 설립된 글로벌 전자 기업으로,</li><li>DX 부문과 DS 부문으로 구성됨.</li></ul></div>
<table><thead><tr><th>주요주주</th><th>보유주식수(보통)</th><th>보유지분(%)</th></tr></thead>
<tbody><tr><td>국민연금공단</td><td>458637667</td><td>7.84</td></tr>
<tr><td>자사주</td><td>136722409</td><td>2.34</td></tr></tbody></table>
<table><thead><tr><th>주요지표</th><th>2025/12(A)</th><th>2026/12(E)</th></tr></thead>
<tbody><tr><td>PER</td><td>28.26</td><td>4.08</td></tr>
<tr><td>EPS</td><td>6,564원</td><td>45,460원</td></tr></tbody></table>
</body></html>"""


def mock_sites(monkeypatch, overrides=None, fail=(), wisereport=WISEREPORT):
    """Serves the APIs above by path; `overrides` replaces a JSON body, URLs containing a `fail` entry raise"""
    bodies = {
        "/api/domestic/detail/005930/price": PRICE,
        "/api/stockSecurity/items/v2/domestic/005930/price-snapshot": SNAPSHOT,
        "/api/stockSecurity/items/v2/domestic/005930/consensus": CONSENSUS,
        "/api/stockSecurity/items/v2/domestic/005930/profile": PROFILE,
        "/api/stockSecurity/rankings/v2/domestic/industries": INDUSTRIES,
        **(overrides or {}),
    }
    requested = []

    def get(url, params=None, headers=None, **kwargs):
        requested.append((url, headers or {}))
        if any(f in url for f in fail):
            raise requests.ConnectionError("connection reset")
        path = urlparse(url).path

        class Response:
            text = wisereport if "wisereport" in url else ""

            def raise_for_status(self):
                pass

            def json(self):
                return bodies[path]

        return Response()

    monkeypatch.setattr(snap.requests, "get", get)
    return requested


def test_factors_values(monkeypatch):
    requested = mock_sites(monkeypatch)

    f = snap.factors("005930")

    # The old key list was missing a comma and merged '동일업종_등락률' with '자사주_보유지분'
    assert list(f) == KEYS
    assert f == {
        '회사개요': '동사는 1969년 설립된 글로벌 전자 기업으로, DX 부문과 DS 부문으로 구성됨.',
        '시가총액': 10868232,  # 억원
        '상장주식수': 5846278608.0,
        '외국인한도주식수': 5846278608.0,  # no limit: exhaustion ratio == holding ratio
        '외국인보유주식수': 2689370741.0,
        '외국인소진율': 46.0,
        '목표주가': 462857.0,
        '최고52주': 374500.0,  # KRX, not NXT
        '최저52주': 102700.0,
        'PER': 5.84,
        'EPS': 31809.0,
        '추정PER': 4.08,
        '추정EPS': 45460.0,
        'PBR': 2.0,
        'BPS': 92903.0,
        '배당수익률': 3.188,
        '동일업종_PER': 4.84,
        '동일업종_등락률': 0.92,
        '자사주_보유지분': 2.34,
        '자사주_주식수': 136722409.0,
    }
    wisereport = [h for url, h in requested if "wisereport" in url]
    assert wisereport and wisereport[0]["User-Agent"].startswith("Mozilla/5.0")


def test_factors_foreign_limit_is_none_when_limited(monkeypatch):
    snapshot = {"krx": {**SNAPSHOT["krx"], "foreignHoldRatio": "20.07", "foreignExhaustionRatio": "50.17"}}
    mock_sites(monkeypatch, {"/api/stockSecurity/items/v2/domestic/005930/price-snapshot": snapshot})

    f = snap.factors("005930")

    assert f['외국인한도주식수'] is None
    assert f['외국인소진율'] == 50.17


def test_factors_without_treasury_stock(monkeypatch):
    mock_sites(monkeypatch, wisereport=WISEREPORT.replace("<tr><td>자사주</td><td>136722409</td><td>2.34</td></tr>", ""))

    f = snap.factors("005930")

    assert f['자사주_주식수'] == 0 and f['자사주_보유지분'] == 0


@pytest.mark.parametrize("fail, missing", [
    ("wisereport", ['회사개요', '추정PER', '추정EPS', 'PBR', 'BPS', '동일업종_PER', '자사주_보유지분', '자사주_주식수']),
    ("/consensus", ['목표주가']),
    ("/profile", ['동일업종_등락률']),
    ("/price", ['시가총액', '상장주식수', '외국인한도주식수', '외국인보유주식수', '외국인소진율',
                '최고52주', '최저52주', 'PER', 'EPS', '배당수익률']),
])
def test_factors_one_source_failing_leaves_only_its_keys_empty(monkeypatch, capsys, fail, missing):
    mock_sites(monkeypatch, fail=(fail,))

    f = snap.factors("005930")

    assert [k for k, v in f.items() if v is None] == missing
    assert "005930" in capsys.readouterr().out
