"""한국 과열도 지수용 데이터 소스 점검(일회성). 결과를 heat_probe.json 으로 저장."""
import json, re, traceback, urllib.request
from datetime import datetime, timezone, timedelta

KST = timezone(timedelta(hours=9))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
out = {"run": datetime.now(KST).isoformat()}


def get(url, data=None, headers=None, enc="utf-8"):
    h = dict(UA); h.update(headers or {})
    r = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(r, timeout=40) as f:
        return f.read().decode(enc, "replace")


def t(name, fn):
    try:
        out[name] = fn()
    except Exception as e:
        out[name] = {"error": repr(e)[:300], "tb": traceback.format_exc()[-600:]}


def pykrx_index():
    from pykrx import stock
    df = stock.get_index_ohlcv("20261101", "20261127", "1001")
    return {"cols": list(df.columns), "tail": df.tail(2).reset_index().astype(str).values.tolist()}


def pykrx_inv():
    from pykrx import stock
    df = stock.get_market_trading_value_by_date("20261101", "20261127", "KOSPI")
    return {"cols": list(df.columns), "tail": df.tail(2).reset_index().astype(str).values.tolist()}


def pykrx_all():
    from pykrx import stock
    df = stock.get_market_ohlcv("20261127", market="KOSPI")
    return {"n": len(df), "cols": list(df.columns), "head": df.head(2).reset_index().astype(str).values.tolist()}


def pykrx_etf():
    from pykrx import stock
    df = stock.get_etf_ohlcv_by_date("20261101", "20261127", "122630")
    return {"cols": list(df.columns), "tail": df.tail(2).reset_index().astype(str).values.tolist()}


def naver_index():
    h = get("https://finance.naver.com/sise/sise_index_day.naver?code=KOSPI&page=1", enc="euc-kr")
    rows = re.findall(r'<td class="date">([\d.]+)</td>(.*?)</tr>', h, re.S)
    return [[d, re.findall(r'>\s*([\d,.\-+]+)\s*<', rest)] for d, rest in rows[:3]]


def naver_inv():
    h = get("https://finance.naver.com/sise/investorDealTrendDay.naver?bizdate=20261127&sosok=01&page=1", enc="euc-kr")
    rows = re.findall(r'<td class="date2">([\d.]+)</td>(.*?)</tr>', h, re.S)
    return [[d, re.findall(r'>\s*([\d,.\-+]+)\s*<', rest)] for d, rest in rows[:3]] or h[:800]


def naver_fchart():
    x = get("https://fchart.stock.naver.com/sise.nhn?symbol=122630&timeframe=day&count=3&requestType=0", enc="euc-kr")
    return re.findall(r'data="([^"]+)"', x)


def freesis(obj):
    def f():
        body = json.dumps({"dmSearch": {"tmpV40": "1000000", "tmpV41": "1", "tmpV1": "D", "tmpV45": "20261101", "tmpV46": "20261127", "OBJ_NM": obj}}).encode()
        txt = get("https://freesis.kofia.or.kr/meta/getMetaDataList.do", data=body, headers={"Content-Type": "application/json; charset=UTF-8", "Referer": "https://freesis.kofia.or.kr/"})
        try:
            j = json.loads(txt)
            ds = j.get("ds1") or j
            return {"keys": list(j.keys())[:10], "rows": ds[:2] if isinstance(ds, list) else str(ds)[:600]}
        except Exception:
            return txt[:600]
    return f


t("pykrx_index", pykrx_index)
t("pykrx_inv", pykrx_inv)
t("pykrx_all", pykrx_all)
t("pykrx_etf", pykrx_etf)
t("naver_index", naver_index)
t("naver_inv", naver_inv)
t("naver_fchart", naver_fchart)
for o in ["STATSCU0100000060BO", "STATSCU0100000070BO", "STATSCU0100000020BO"]:
    t("freesis_" + o, freesis(o))
json.dump(out, open("heat_probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False)[:3000])
