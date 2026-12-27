# KRX (data.krx.co.kr, kind.krx.co.kr) 공통 요청 함수
# 2026-12-25 부터 KRX 통계 조회에 로그인이 필요 없다 (KRX Data Marketplace 회원제 운영 범위 변경)
# 단, KRX 는 자동화된 대량 조회를 감지하면 해당 IP 의 접속을 1일간 제한한다.
# 그래서 요청은 프로세스 안에서 한 번에 하나씩, 간격을 두고 보낸다

import threading
import time
import requests
import pandas as pd

_KRX_URL = 'https://data.krx.co.kr/comm/bldAttendant/'
_TIMEOUT = 30
_MIN_INTERVAL = 0.2 # 요청이 끝난 뒤 다음 요청까지의 최소 간격(초). KRX 가 허용량을 공개하지 않아 안전을 보장하는 값은 아니다
_BLOCK_COOLDOWN = 600 # 접속 제한을 확인한 뒤 다시 요청하지 않는 시간(초)

KRX_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36',
    'Referer': 'https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd',
}

_lock = threading.Lock()
_last_request = None
_blocked_at = None


class KrxAccessRestrictedError(ValueError):
    '''
    KRX 가 자동화된 대량 조회로 판단해 이 IP 의 접속을 제한한 상태
    '''
    def __init__(self):
        super().__init__(
            'KRX has temporarily restricted access from this IP (usually for 1 day) because it detected '
            'bulk automated requests. Wait until the restriction ends, then request fewer symbols and shorter periods. '
            'KRX 가 자동화된 대량 조회를 감지해 이 IP 의 접속을 일시적으로 제한했습니다(보통 1일). '
            '제한이 풀린 뒤 종목 수와 기간을 줄여 조회하세요.')


def krx_request(method, url, **kwargs):
    '''
    KRX 에 요청을 보낸다. 여러 스레드에서 호출해도 한 번에 하나씩 간격을 두고 보낸다
    '''
    global _last_request, _blocked_at
    with _lock:
        if _blocked_at is not None and time.monotonic() - _blocked_at < _BLOCK_COOLDOWN:
            raise KrxAccessRestrictedError()
        if _last_request is not None:
            time.sleep(max(0, _last_request + _MIN_INTERVAL - time.monotonic()))
        try:
            r = requests.request(method, url, headers=KRX_HEADERS, timeout=_TIMEOUT, **kwargs)
        finally:
            _last_request = time.monotonic()
        # 접속 제한 안내는 HTTP 200 의 HTML 페이지로 온다
        if 'KDM 이용 제한 안내' in r.text:
            _blocked_at = time.monotonic()
            raise KrxAccessRestrictedError()
        _blocked_at = None
        return r

def _to_json(r, what):
    try:
        if r.status_code == 200:
            return r.json()
    except ValueError:
        pass
    # 'LOGOUT', 'INVALIDPERIOD2' 처럼 짧은 오류 코드이거나 HTML 오류 페이지다
    detail = 'unexpected HTML page' if '<html' in r.text.lower() else ' '.join(r.text.split())[:100]
    raise ValueError(f'KRX request failed: {what} (HTTP {r.status_code}) {detail}')

def krx_json(data):
    '''
    통계 데이터 조회 (data['bld']: 화면 코드)
    '''
    return _to_json(krx_request('POST', _KRX_URL + 'getJsonData.cmd', data=data), data['bld'])

def krx_last_trading_date(date=None):
    '''
    데이터가 있는 가장 최근 거래일. date 를 지정하면 그 날짜에서 가장 가까운 이전 영업일
    '''
    params = {'baseName': 'krx.mdc.i18n.component', 'key': 'B128.bld'}
    if date is not None:
        params.update({'key': 'B161.bld', 'inDate': pd.to_datetime(date).strftime('%Y%m%d')})
    r = krx_request('GET', _KRX_URL + 'executeForResourceBundle.cmd', params=params)
    output = _to_json(r, params['key'])['result']['output'][0]
    return pd.to_datetime(output['max_work_dt' if date is None else 'bis_work_dt']).to_pydatetime()
