"""한국 과열도 지수용 데이터 소스 점검(일회성, 3차). 결과를 heat_probe.json 으로 저장."""
import json, traceback, urllib.request
from datetime import datetime, timezone, timedelta

KST = timezone(timedelta(hours=9))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
out = {"run": datetime.now(KST).isoformat()}


def get(url, headers=None, data=None, timeout=25):
    h = {"User-Agent": UA}; h.update(headers or {})
    r = urllib.request.Request(url, headers=h, data=data)
    with urllib.request.urlopen(r, timeout=timeout) as f:
        b = f.read()
    for enc in ("utf-8", "euc-kr"):
        try:
            return b.decode(enc)
        except Exception:
            pass
    return b.decode("utf-8", "replace")


def t(name, url, headers=None, n=500, data=None, timeout=25):
    try:
        txt = get(url, headers, data, timeout)
        out[name] = {"len": len(txt), "body": txt[:n]}
    except Exception as e:
        out[name] = {"error": repr(e)[:200]}


D = {"Referer": "https://finance.daum.net/"}
# 다음 지수 일별: 한 페이지 최대 몇 개, 얼마나 과거까지
try:
    j = json.loads(get("https://finance.daum.net/api/market_index/days?page=1&perPage=200&market=KOSPI&pagination=true", D))
    out["daum_pp200"] = {"n": len(j.get("data", [])), "keys": list(j.keys()), "total": j.get("totalCount"), "pages": j.get("totalPages"), "first": j["data"][0] if j.get("data") else None, "last": j["data"][-1]["date"] if j.get("data") else None}
    tp = j.get("totalPages") or 1
    j2 = json.loads(get("https://finance.daum.net/api/market_index/days?page=%d&perPage=200&market=KOSPI&pagination=true" % tp, D))
    out["daum_lastpage"] = {"n": len(j2.get("data", [])), "last": j2["data"][-1]["date"] if j2.get("data") else None}
except Exception as e:
    out["daum_pp200"] = {"error": repr(e)[:300]}
t("daum_kosdaq", "https://finance.daum.net/api/market_index/days?page=1&perPage=2&market=KOSDAQ&pagination=true", D, 400)
t("daum_etf_pp", "https://finance.daum.net/api/quote/A252670/days?symbolCode=A252670&page=1&perPage=200&pagination=true", D, 300)
t("naver_mv", "https://m.stock.naver.com/api/stocks/marketValue/KOSPI?page=1&pageSize=3", None, 900)
t("naver_mv2", "https://m.stock.naver.com/api/stocks/marketValue/all?page=1&pageSize=3&sosok=0", None, 600)
t("daum_trend_rank", "https://finance.daum.net/api/trend/market_capitalization?page=1&perPage=3&fieldName=marketCap&order=desc&market=KOSPI&pagination=true", D, 900)
t("fchart_samsung_long", "https://fchart.stock.naver.com/sise.nhn?symbol=005930&timeframe=day&count=1800&requestType=0", None, 300)
t("kofia_home", "https://freesis.kofia.or.kr/", None, 200, timeout=15)
t("kofia_http", "http://freesis.kofia.or.kr/", None, 200, timeout=15)
t("naver_m_deposit", "https://m.stock.naver.com/api/home/deposit", None, 400)
t("naver_m_dep2", "https://m.stock.naver.com/front-api/marketIndex/deposit", None, 400)
t("daum_deposit", "https://finance.daum.net/api/market/deposits?page=1&perPage=3&pagination=true", D, 400)
t("daum_credit", "https://finance.daum.net/api/market/credit_balances?page=1&perPage=3&pagination=true", D, 400)
json.dump(out, open("heat_probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("done")
