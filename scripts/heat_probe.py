"""한국 과열도 지수용 데이터 소스 점검(일회성, 2차). 결과를 heat_probe.json 으로 저장."""
import json, os, traceback, urllib.request
from datetime import datetime, timezone, timedelta

KST = timezone(timedelta(hours=9))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
out = {"run": datetime.now(KST).isoformat(), "krx_key_set": bool(os.environ.get("KRX_API_KEY", "").strip())}


def get(url, headers=None, data=None):
    h = {"User-Agent": UA}; h.update(headers or {})
    r = urllib.request.Request(url, headers=h, data=data)
    with urllib.request.urlopen(r, timeout=30) as f:
        b = f.read()
        ct = f.headers.get("Content-Type", "")
    for enc in ("utf-8", "euc-kr"):
        try:
            return f.status if hasattr(f, "status") else 200, ct, b.decode(enc)
        except Exception:
            pass
    return 200, ct, b.decode("utf-8", "replace")


def t(name, url, headers=None, n=700, data=None):
    try:
        s, ct, txt = get(url, headers, data)
        out[name] = {"status": s, "ct": ct, "body": txt[:n]}
    except Exception as e:
        out[name] = {"error": repr(e)[:300]}


D = {"Referer": "https://finance.daum.net/"}
t("daum_index_days", "https://finance.daum.net/api/market_index/days?page=1&perPage=3&market=KOSPI&pagination=true", D)
t("daum_investor_days", "https://finance.daum.net/api/investor/days?page=1&perPage=3&market=KOSPI&pagination=true", D)
t("daum_investor_days2", "https://finance.daum.net/api/investor/market/days?page=1&perPage=3&market=KOSPI&pagination=true", D)
t("daum_etf", "https://finance.daum.net/api/quote/A122630/days?symbolCode=A122630&page=1&perPage=3&pagination=true", D)
t("naver_m_price", "https://m.stock.naver.com/api/index/KOSPI/price?pageSize=3&page=1")
t("naver_m_basic", "https://m.stock.naver.com/api/index/KOSPI/basic")
t("naver_m_trend", "https://m.stock.naver.com/api/index/KOSPI/trend")
t("naver_api_trend", "https://api.stock.naver.com/index/KOSPI/trend")
t("naver_fchart_kospi", "https://fchart.stock.naver.com/sise.nhn?symbol=KOSPI&timeframe=day&count=3&requestType=0", n=500)
t("naver_fchart_kosdaq", "https://fchart.stock.naver.com/sise.nhn?symbol=KOSDAQ&timeframe=day&count=3&requestType=0", n=500)
t("naver_fchart_kpi200", "https://fchart.stock.naver.com/sise.nhn?symbol=KPI200&timeframe=day&count=3&requestType=0", n=500)
t("yahoo_ks11", "https://query1.finance.yahoo.com/v8/finance/chart/%5EKS11?range=5d&interval=1d", n=500)
key = os.environ.get("KRX_API_KEY", "").strip()
if key:
    for nm, path in [("krx_kospi_dd", "idx/kospi_dd_trd"), ("krx_stk_bydd", "sto/stk_bydd_trd"), ("krx_etf_bydd", "etp/etf_bydd_trd")]:
        t(nm, "https://data-dbg.krx.co.kr/svc/apis/%s?basDd=20261127" % path, {"AUTH_KEY": key}, n=900)
json.dump(out, open("heat_probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("done")
