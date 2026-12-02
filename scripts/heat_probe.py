"""과열도 13개 지표용 데이터 소스 점검(일회성). 결과를 heat_probe.json 으로 저장."""
import json, os, urllib.request, urllib.parse
from datetime import datetime, timezone, timedelta

KST = timezone(timedelta(hours=9))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
out = {"run": datetime.now(KST).isoformat(), "krx_key_set": bool(os.environ.get("KRX_API_KEY", "").strip())}


def get(url, headers=None, data=None, timeout=25):
    h = {"User-Agent": UA}; h.update(headers or {})
    with urllib.request.urlopen(urllib.request.Request(url, headers=h, data=data), timeout=timeout) as f:
        b = f.read()
    for enc in ("utf-8", "euc-kr"):
        try:
            return b.decode(enc)
        except Exception:
            pass
    return b.decode("utf-8", "replace")


def t(name, url, headers=None, n=900, data=None):
    try:
        txt = get(url, headers, data)
        out[name] = {"len": len(txt), "body": txt[:n]}
    except Exception as e:
        out[name] = {"error": repr(e)[:200]}


D = {"Referer": "https://finance.daum.net/"}
t("daum_quote_kospi", "https://finance.daum.net/api/quotes/KOSPI?summary=false&changeStatistics=true", D)
t("daum_index_sise", "https://finance.daum.net/api/market_index/KOSPI", D)
t("daum_stock_005930", "https://finance.daum.net/api/quotes/A005930?summary=false&changeStatistics=true", D, 1500)
t("naver_idx_integ", "https://m.stock.naver.com/api/index/KOSPI/integration", None, 1500)
t("naver_stk_integ", "https://m.stock.naver.com/api/stock/005930/integration", None, 2500)
t("naver_stk_finance", "https://m.stock.naver.com/api/stock/005930/finance/annual", None, 1500)
# KRX 정보데이터시스템 직접 호출(로그인 없이 되는지)
body = urllib.parse.urlencode({"bld": "dbms/MDC/STAT/standard/MDCSTAT00702", "locale": "ko_KR", "searchType": "P", "idxIndMidclssCd": "02", "trdDd": "20261127", "tboxindIdx_finder_equidx0_0": "코스피", "indIdx": "1", "indIdx2": "001", "codeNmindIdx_finder_equidx0_0": "코스피", "param1indIdx_finder_equidx0_0": "", "strtDd": "20261101", "endDd": "20261127", "csvxls_isNo": "false"}).encode()
t("krx_per_pbr", "https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd", {"Referer": "https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201010106", "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", "X-Requested-With": "XMLHttpRequest"}, 900, body)
key = os.environ.get("KRX_API_KEY", "").strip()
if key:
    t("krx_api_kospi_dd", "https://data-dbg.krx.co.kr/svc/apis/idx/kospi_dd_trd?basDd=20261127", {"AUTH_KEY": key})
t("index_go_kr", "https://www.index.go.kr/unity/potal/main/EachDtlPageDetail.do?idx_cd=1079", None, 400)
json.dump(out, open("heat_probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("done")
