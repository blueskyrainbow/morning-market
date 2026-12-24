"""금리·환율·원자재 띠 14개 지표의 최근 2년 주간 추이를 tape_hist.json 으로 저장.

출처: FRED(미국 금리·스프레드), 한국은행 ECOS 공개 샘플 API(국고채 3·10년 일별, 기준금리 월별),
Yahoo Finance 차트(원/달러, WTI, 금, 비트코인; 실패하면 FRED 대체 시리즈).
각 지표는 주마다 마지막 관측값 + 맨 끝에 최신 관측값을 둔다.
"""
import csv, io, json, sys, time, urllib.request
from datetime import date, datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
TODAY = datetime.now(KST).date()
START = TODAY - timedelta(days=740)


def get(url, tries=2, timeout=20):
    err = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa
            err = e
            time.sleep(2)
    raise err


def fred(sid):
    url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=%s&cosd=%s" % (sid, START.isoformat())
    try:
        t = get(url, tries=1, timeout=90)
    except Exception:
        req = urllib.request.Request(url, headers={"User-Agent": "curl/8.5.0", "Accept": "*/*"})
        with urllib.request.urlopen(req, timeout=90) as r:
            t = r.read().decode("utf-8", "replace")
    out = {}
    for row in csv.reader(io.StringIO(t)):
        if len(row) >= 2 and row[0][:1].isdigit():
            try:
                out[row[0]] = float(row[1])
            except ValueError:
                pass
    if not out:
        raise RuntimeError("FRED %s empty" % sid)
    return out


def yahoo(sym):
    t = get("https://query1.finance.yahoo.com/v8/finance/chart/%s?range=2y&interval=1d" % urllib.request.quote(sym))
    r = json.loads(t)["chart"]["result"][0]
    out = {}
    for ts, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]):
        if c is not None:
            out[datetime.fromtimestamp(ts, timezone.utc).date().isoformat()] = float(c)
    if len(out) < 100:
        raise RuntimeError("Yahoo %s short" % sym)
    return out


def ecos_daily(code, cache):
    """ECOS 샘플 키는 한 번에 10건이라 2주 창으로 나눠 받고, 이전 결과는 cache 로 재사용."""
    have = dict(cache or {})
    last = max(have) if have else None
    d0 = (date.fromisoformat(last) - timedelta(days=7)) if last else START
    fails = 0
    while d0 <= TODAY:
        d1 = min(d0 + timedelta(days=13), TODAY)
        url = "https://ecos.bok.or.kr/api/StatisticSearch/sample/json/kr/1/10/817Y002/D/%s/%s/%s" % (
            d0.strftime("%Y%m%d"), d1.strftime("%Y%m%d"), code)
        try:
            rows = json.loads(get(url)).get("StatisticSearch", {}).get("row", [])
            fails = 0
        except Exception as e:
            rows = []
            fails += 1
            print("  ECOS fail", code, d0, e, flush=True)
            if fails >= 3:
                break
        for r in rows:
            t = r["TIME"]
            have["%s-%s-%s" % (t[:4], t[4:6], t[6:8])] = float(r["DATA_VALUE"])
        d0 = d1 + timedelta(days=1)
        time.sleep(0.4)
    return {k: v for k, v in have.items() if k >= START.isoformat()}


def ecos_base_rate():
    out = {}
    y0 = START.year
    months = []
    y, m = START.year, START.month
    while (y, m) <= (TODAY.year, TODAY.month):
        months.append("%d%02d" % (y, m))
        m += 1
        if m > 12:
            y, m = y + 1, 1
    for i in range(0, len(months), 10):
        a, b = months[i], months[min(i + 9, len(months) - 1)]
        url = "https://ecos.bok.or.kr/api/StatisticSearch/sample/json/kr/1/10/722Y001/M/%s/%s/0101000" % (a, b)
        try:
            for r in json.loads(get(url)).get("StatisticSearch", {}).get("row", []):
                out["%s-%s-01" % (r["TIME"][:4], r["TIME"][4:6])] = float(r["DATA_VALUE"])
        except Exception:
            pass
        time.sleep(0.4)
    return out


def weekly(series, digits):
    """주(월~일)마다 마지막 관측값, 끝에 최신 관측값."""
    ks = sorted(k for k in series if k >= START.isoformat())
    if not ks:
        return [], []
    by = {}
    for k in ks:
        d = date.fromisoformat(k)
        wk = (d - timedelta(days=d.weekday())).isoformat()
        by[wk] = k
    ds = sorted(by.values())
    if ds[-1] != ks[-1]:
        ds.append(ks[-1])
    return ds, [round(series[d], digits) for d in ds]


MAW = {"hy": (30, 60), "us10": (20, 60), "kr10": (20, 60)}


def month_end(series):
    """월별 마지막 관측값(진행 중인 달은 최신 값). {'YYYY-MM': 값}"""
    out = {}
    for k in sorted(series):
        out[k[:7]] = round(series[k], 3)
    return out


SPEC = [
    # key, 띠 이름, 단위, 소수, 원천 목록, 기준선, 설명
    ("us10", "미국 10년물", "%", 3, [("fred", "DGS10"), ("yahoo", "^TNX")], None, "FRED DGS10(미 재무부 10년 만기 국채 수익률, 일별). FRED 접속 실패 시 Yahoo ^TNX"),
    ("us2", "미국 2년물", "%", 3, [("fred", "DGS2"), ("yahoo", "2YY=F")], None, "FRED DGS2(2년 만기 국채 수익률, 일별). FRED 접속 실패 시 Yahoo 2YY=F(CBOT 2년물 금리 선물)"),
    ("hy", "미국 하이일드 스프레드", "%p", 2, [("fred", "BAMLH0A0HYM2")], 4, "FRED BAMLH0A0HYM2(ICE BofA 미국 하이일드 OAS, 1~2영업일 늦음). 점선 4%p는 위험자산 축소 경계선"),
    ("ffr", "미국 기준금리", "%", 2, [("fred", "DFEDTARU")], None, "FRED DFEDTARU(연방기금 목표금리 상단)"),
    ("s102", "미국 10년-2년 금리차", "%p", 2, [("fred", "T10Y2Y")], 0, "FRED T10Y2Y. 0 아래는 장단기 금리 역전"),
    ("s103", "미국 10년-3개월 금리차", "%p", 2, [("fred", "T10Y3M")], 0, "FRED T10Y3M. 0 아래는 장단기 금리 역전"),
    ("tips", "미국 10년 TIPS 금리", "%", 2, [("fred", "DFII10")], None, "FRED DFII10(10년 물가연동국채 실질금리, 일별, 1~2영업일 늦음). 사용자가 알려 준 최신 값(tips_manual.json)을 덧붙임"),
    ("kr10", "한국 10년물", "%", 3, [("ecos", "010210000")], None, "한국은행 ECOS 국고채(10년) 일별 최종호가"),
    ("kr3", "한국 3년물", "%", 3, [("ecos", "010200000")], None, "한국은행 ECOS 국고채(3년) 일별 최종호가"),
    ("kr103", "한국 10년-3년 금리차", "%p", 3, [("ecosdiff", "010210000-010200000")], 0, "한국은행 ECOS 국고채 10년물 최종호가에서 3년물을 뺀 값(같은 날짜만). 0 아래는 장단기 금리 역전"),
    ("krbase", "한국 기준금리", "%", 2, [("ecosbase", "")], None, "한국은행 ECOS 기준금리(월별, 그 달에 바뀌면 월말 값)"),
    ("krw", "원/달러", "원", 1, [("yahoo", "KRW=X"), ("fred", "DEXKOUS")], None, "Yahoo Finance KRW=X(뉴욕 기준 종가, 서울 외환시장 15:30 값과 다를 수 있음). 실패 시 FRED DEXKOUS"),
    ("wti", "WTI", "달러/배럴", 2, [("yahoo", "CL=F"), ("fred", "DCOILWTICO")], None, "Yahoo Finance CL=F(근월물 선물 종가). 실패 시 FRED DCOILWTICO"),
    ("gold", "금", "달러/온스", 1, [("yahoo", "GC=F")], None, "Yahoo Finance GC=F(COMEX 금 선물 근월물 종가)"),
    ("btc", "비트코인", "달러", 0, [("yahoo", "BTC-USD"), ("fred", "CBBTCUSD")], None, "Yahoo Finance BTC-USD(UTC 기준 일 종가). 실패 시 FRED CBBTCUSD(코인베이스)"),
]


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "tape_hist.json"
    try:
        old = json.load(open(path, encoding="utf-8"))
    except Exception:
        old = {}
    cache = old.get("_ecos", {})
    out = {"updated": datetime.now(KST).strftime("%Y-%m-%dT%H:%M+09:00"), "items": {}, "_ecos": {}}
    errors = []
    base = None
    monthly = {}
    for key, name, unit, dg, srcs, ref, note in SPEC:
        ser, used = None, None
        print("fetch", key, flush=True)
        for kind, sid in srcs:
            try:
                if kind == "fred":
                    ser = fred(sid)
                elif kind == "yahoo":
                    ser = yahoo(sid)
                elif kind == "ecos":
                    ser = ecos_daily(sid, cache.get(sid))
                    out["_ecos"][sid] = ser
                elif kind == "ecosbase":
                    base = base or ecos_base_rate()
                    ser = base
                elif kind == "ecosdiff":
                    a, b = sid.split("-")
                    sa, sb = out["_ecos"].get(a) or {}, out["_ecos"].get(b) or {}
                    ser = {d: sa[d] - sb[d] for d in sa if d in sb}
                if ser:
                    used = sid
                    break
            except Exception as e:
                errors.append("%s %s: %s" % (key, sid, e))
                ser = None
        if not ser:
            if key in old.get("items", {}):
                out["items"][key] = old["items"][key]
                out["items"][key]["stale"] = True
            if kind == "ecos" and sid in cache:
                out["_ecos"][sid] = cache[sid]
            continue
        ma = None
        if key == "hy":
            # 사용자가 알려 준 최신 ICE 값(hy_manual.json)을 FRED 일별 값 뒤에 덧붙이고(같은 날짜면 이 값 우선), 30·60영업일 이동평균을 같이 계산
            try:
                man = json.load(open("hy_manual.json", encoding="utf-8")).get("values", {})
                ser = dict(ser)
                ser.update({k: float(v) for k, v in man.items()})
            except Exception as e:
                errors.append("hy_manual: %s" % e)
        if key == "tips":
            try:
                man = json.load(open("tips_manual.json", encoding="utf-8")).get("values", {})
                ser = dict(ser)
                ser.update({k: float(v) for k, v in man.items()})
            except Exception as e:
                errors.append("tips_manual: %s" % e)
        if key in MAW:
            days = sorted(ser)
            ma = {}
            for w in MAW[key]:
                m = {}
                for i, d in enumerate(days):
                    if i >= w - 1:
                        m[d] = sum(ser[x] for x in days[i - w + 1:i + 1]) / w
                ma[str(w)] = m
        if key in ("us10", "kr10"):
            monthly[key] = month_end(ser)
        if kind == "ecosbase":
            ds = sorted(ser)
            vs = [round(ser[d], dg) for d in ds]
        else:
            ds, vs = weekly(ser, dg)
        item = {"name": name, "u": unit, "d": ds, "v": vs, "n": note, "src": used}
        if key == "tips":
            dd = sorted(ser)
            item["last"] = [dd[-1], round(ser[dd[-1]], dg)]
            if len(dd) > 1:
                item["prev"] = [dd[-2], round(ser[dd[-2]], dg)]
        if ma:
            item["ma"] = {w: [round(m[d], 3) if d in m else None for d in ds] for w, m in ma.items()}
        if ref is not None:
            item["ref"] = ref
        out["items"][key] = item
    for key, sym in (("kospi", "^KS11"), ("ndx", "^NDX")):
        try:
            monthly[key] = month_end(yahoo(sym))
        except Exception as e:
            errors.append("monthly %s: %s" % (key, e))
            if key in old.get("monthly", {}):
                monthly[key] = old["monthly"][key]
    for key in ("us10", "kr10"):
        if key not in monthly and key in old.get("monthly", {}):
            monthly[key] = old["monthly"][key]
    out["monthly"] = monthly
    if "bottom" in old:   # 바닥 신호 그래프 데이터(bottom_hist.py 가 이어서 갱신)
        out["bottom"] = old["bottom"]
    if errors:
        out["errors"] = errors[:20]
    if not out["items"]:
        raise SystemExit("no data")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("ok", {k: (len(v["d"]), v["d"][-1] if v["d"] else None) for k, v in out["items"].items()}, errors)


if __name__ == "__main__":
    main()
