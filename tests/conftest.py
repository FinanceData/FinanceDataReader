import os

import pytest
import requests

from FinanceDataReader.krx import _http

# KRX 는 자동화된 대량 조회를 감지하면 IP 를 1일간 차단한다. 테스트를 반복 실행하다 차단되지 않도록
# KRX 에 실제로 요청하는 테스트는 기본으로 건너뛰고, FDR_KRX_LIVE=1 일 때만 실행한다
KRX_LIVE = os.environ.get('FDR_KRX_LIVE') == '1'


@pytest.fixture(autouse=True)
def krx_access(monkeypatch):
    monkeypatch.setattr(_http, '_blocked_at', None)
    if KRX_LIVE:
        return
    monkeypatch.setattr(_http, '_MIN_INTERVAL', 0)
    send = requests.Session.send

    def guarded_send(self, request, **kwargs):
        if 'krx.co.kr' in request.url:
            pytest.skip('sends a request to KRX (set FDR_KRX_LIVE=1 to run)')
        return send(self, request, **kwargs)

    monkeypatch.setattr(requests.Session, 'send', guarded_send)
