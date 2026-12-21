"""한국 주식시장(코스피) 지수 3종 → kospi_heat.json
  ① 코스피 과열도(15개 지표, 데이터가 없는 2개는 제외하고 남은 배점으로 환산)
  ② 한국 공포·탐욕 지수(7개 지표 동일 가중, 최근 1년 백분위)
  ③ 한국 고점 위험도(8개 지표, 데이터가 없는 1개는 제외)
  ④ ①×③ 매매 매트릭스 위치

(아래는 초기 과열도 설명) 8개 지표를 각각 0(냉각)~100(과열) 점수로 바꾸고 가중 평균한다.
점수는 대부분 '최근 5년(1,250거래일) 안에서 지금 값이 몇 번째로 높은가'(백분위)다.

 가격      ① 200일 이격(가중 0.5) ② 60일 수익률(가중 0.5) ③ 상승장 변동성
 레버리지  ④ 신용융자 증가율 ⑤ 레버리지 ETF 선호 ⑥ 개인 순매수(상승 구간만)
 쏠림·열기 ⑦ 지수-종목 괴리 ⑧ 회전율

데이터(모두 GitHub 서버에서 접속 가능한 공개 시세):
 - 다음 금융 지수 일별(코스피 종가·거래대금·개인 순매수) https://finance.daum.net/api/market_index/days
 - 다음 금융 종목 일별(레버리지·인버스 ETF 거래대금) https://finance.daum.net/api/quote/A{code}/days
 - 네이버 시가총액 상위 종목 목록 + 네이버 차트 일별 종가(시장 폭 계산)
 - 신용융자: 금융투자협회가 GitHub 서버 접속을 막아 저장소의 kospi_credit.json(보도 값 기록)을 쓴다.
"""
import json, math, re, sys, time, urllib.request
from datetime import datetime, timezone, timedelta, date

KST = timezone(timedelta(hours=9))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
DAUM = {"Referer": "https://finance.daum.net/"}
NDAYS = 1900          # 받아 올 거래일 수(약 7.5년)
WIN = 1250            # 백분위 기준 기간(5년)
MINWIN = 250          # 백분위 계산 최소 표본
LEV = ["122630", "123320"]      # KODEX 레버리지, TIGER 레버리지
INV = ["114800", "252670"]      # KODEX 인버스, KODEX 200선물인버스2X
diag = {}


def get(url, headers=None, tries=3, timeout=40):
    h = {"User-Agent": UA}; h.update(headers or {})
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as f:
                b = f.read()
            try:
                return b.decode("utf-8")
            except UnicodeDecodeError:
                return b.decode("euc-kr", "replace")
        except Exception as e:
            err = e
            time.sleep(2 + i * 3)
    raise err


def daum_pages(url_fmt, n):
    rows, page = [], 1
    while len(rows) < n:
        j = json.loads(get(url_fmt % page, DAUM))
        d = j.get("data") or []
        if not d:
            break
        rows += d
        if page >= (j.get("totalPages") or 1):
            break
        page += 1
        time.sleep(0.3)
    return rows


def kospi_daily():
    rows = daum_pages("https://finance.daum.net/api/market_index/days?page=%d&perPage=200&market=KOSPI&pagination=true", NDAYS)
    out = {}
    for r in rows:
        d = r["date"][:10]
        out[d] = {"close": float(r["tradePrice"]), "value": float(r.get("accTradePrice") or 0) * 1e6,
                  "ind": r.get("individualStraightPurchasePrice"), "frn": r.get("foreignStraightPurchasePrice")}
    return out


def etf_value(code):
    rows = daum_pages("https://finance.daum.net/api/quote/A%s/days?symbolCode=A%s&page=%%d&perPage=200&pagination=true" % (code, code), NDAYS)
    return {r["date"][:10]: float(r.get("accTradePrice") or 0) for r in rows}


def top_codes(n=200):
    codes = []
    for p in range(1, 5):
        j = json.loads(get("https://m.stock.naver.com/api/stocks/marketValue/KOSPI?page=%d&pageSize=100" % p))
        for s in j.get("stocks", []):
            if s.get("stockEndType") == "stock":
                codes.append(s["itemCode"])
        if len(codes) >= n:
            break
    return codes[:n]


def fchart(code, count=NDAYS):
    x = get("https://fchart.stock.naver.com/sise.nhn?symbol=%s&timeframe=day&count=%d&requestType=0" % (code, count))
    out = {}
    for it in re.findall(r'data="([^"]+)"', x):
        p = it.split("|")
        if len(p) >= 5 and p[4] not in ("", "0"):
            out["%s-%s-%s" % (p[0][:4], p[0][4:6], p[0][6:8])] = float(p[4])
    return out


def pct_series(x, win=None, minwin=None):
    """각 시점 t의 값이 직전 WIN 거래일(자신 포함) 안에서 몇 백분위인지. 표본이 MINWIN 미만이면 None."""
    out = [None] * len(x)
    for t, v in enumerate(x):
        if v is None:
            continue
        lo = max(0, t - (win or WIN) + 1)
        wv = [w for w in x[lo:t + 1] if w is not None]
        if len(wv) < (minwin or MINWIN):
            continue
        less = sum(1 for w in wv if w < v); eq = sum(1 for w in wv if w == v)
        out[t] = round(100.0 * (less + 0.5 * eq) / len(wv), 1)
    return out


def credit_series(days):
    """보도 값 기록(kospi_credit.json)을 거래일에 선형 보간. 기록 범위 밖은 None."""
    try:
        h = json.load(open("kospi_credit.json", encoding="utf-8"))["history"]
    except Exception as e:
        diag["credit"] = repr(e); return [None] * len(days), None
    pts = sorted((datetime.strptime(p["date"], "%Y-%m-%d").date(), float(p["value"])) for p in h)
    out = []
    for d in days:
        dd = datetime.strptime(d, "%Y-%m-%d").date()
        v = None
        for (a, va), (b, vb) in zip(pts, pts[1:]):
            if a <= dd <= b:
                v = va + (vb - va) * (dd - a).days / max(1, (b - a).days); break
        if v is None and pts and dd > pts[-1][0] and (dd - pts[-1][0]).days <= 30:
            v = pts[-1][1]   # 마지막 보도 뒤 30일까지는 마지막 값을 유지
        out.append(v)
    return out, pts[-1]


def kosdaq_close():
    rows = daum_pages("https://finance.daum.net/api/market_index/days?page=%d&perPage=200&market=KOSDAQ&pagination=true", NDAYS)
    return {r["date"][:10]: float(r["tradePrice"]) for r in rows}


def _num(x):
    try:
        return float(re.sub(r"[^0-9.\-]", "", str(x)))
    except Exception:
        return None


def naver_total_cap(market):
    """네이버 시가총액 순위 목록을 끝까지 합산(원). 항목 marketValue 단위는 첫 항목으로 확인해 diag 에 남김."""
    tot, page, first = 0.0, 1, None
    while page <= 40:
        j = json.loads(get("https://m.stock.naver.com/api/stocks/marketValue/%s?page=%d&pageSize=100" % (market, page), tries=2, timeout=15))
        st = j.get("stocks") or []
        if not st:
            break
        for s in st:
            v = _num(s.get("marketValue"))
            if first is None:
                first = {k: s.get(k) for k in ("itemCode", "stockName", "marketValue", "marketValueHangeul")}
            if v:
                tot += v
        if len(st) < 100:
            break
        page += 1
        time.sleep(0.2)
    diag["cap_" + market] = {"first": first, "pages": page, "sum_raw": tot}
    return tot * 1e8   # 억원 → 원


def naver_pbr(codes):
    """상위 종목 PBR 을 시가총액 가중 합산: Σ시총 / Σ(시총/PBR)."""
    num = den = 0.0; used = 0; t0 = time.time()
    for c in codes:
        if time.time() - t0 > 240:
            diag["pbr_budget"] = "4분 초과로 중단"; break
        try:
            j = json.loads(get("https://m.stock.naver.com/api/stock/%s/integration" % c, tries=1, timeout=10))
            info = {t.get("code"): t.get("value") for t in j.get("totalInfos", [])}
            cap_txt = info.get("marketValue") or ""
            jo = re.search(r"([\d,]+)조", cap_txt); ek = re.search(r"([\d,]+)억", cap_txt)
            cap = (_num(jo.group(1)) * 1e12 if jo else 0) + (_num(ek.group(1)) * 1e8 if ek else 0)
            pbr = _num(info.get("pbr"))
            if cap > 0 and pbr and pbr > 0:
                num += cap; den += cap / pbr; used += 1
        except Exception:
            pass
        time.sleep(0.1)
    diag["pbr_stocks"] = used
    return num / den if den > 0 and used >= 100 else None


def valuation_series(days, close, key, hold_days):
    """보도 값 PER/PBR 을 (지수 ÷ 배수)로 바꿔 날짜 보간 → 날짜별 배수 = 지수 ÷ 보간값."""
    try:
        v = json.load(open("kospi_valuation.json", encoding="utf-8"))
    except Exception as e:
        diag["valuation"] = repr(e); return [None] * len(days), None, {}
    idx = {d: c for d, c in zip(days, close)}
    pts = []
    for p in v.get(key, []):
        d = p["date"]
        k = idx.get(d)
        if k is None:   # 휴장일이면 직전 거래일 종가
            prev = [x for x in days if x <= d]
            k = idx[prev[-1]] if prev else None
        if k and p.get("value"):
            pts.append((datetime.strptime(d, "%Y-%m-%d").date(), k / float(p["value"])))
    pts.sort()
    base = [None] * len(days)
    for i, d in enumerate(days):
        dd = datetime.strptime(d, "%Y-%m-%d").date()
        for (a, va), (b, vb) in zip(pts, pts[1:]):
            if a <= dd <= b:
                base[i] = va + (vb - va) * (dd - a).days / max(1, (b - a).days); break
        if base[i] is None and pts and dd > pts[-1][0] and (dd - pts[-1][0]).days <= hold_days:
            base[i] = pts[-1][1]
    mult = [close[i] / base[i] if base[i] else None for i in range(len(days))]
    last = v.get(key, [])[-1] if v.get(key) else None
    return mult, last, v.get("ref", {})


def norm_score(x, ref):
    """참고 범위(lo~hi 를 5~95% 구간으로 보는 정규분포 근사)에서 몇 백분위인지."""
    if x is None or not ref:
        return None
    sd = (ref["hi"] - ref["lo"]) / 3.29
    z = (x - ref["mean"]) / sd
    return round(50 * (1 + math.erf(z / math.sqrt(2))), 1)


def top_codes_mkt(market, n):
    codes = []
    for p in range(1, 6):
        j = json.loads(get("https://m.stock.naver.com/api/stocks/marketValue/%s?page=%d&pageSize=100" % (market, p)))
        for s in j.get("stocks", []):
            if s.get("stockEndType") == "stock":
                codes.append(s["itemCode"])
        if len(codes) >= n:
            break
    return codes[:n]


def fred_daily(sid):
    import csv, io
    url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=%s&cosd=%s" % (sid, (date.today() - timedelta(days=1200)).isoformat())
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


def yahoo_daily(sym, rng="7y"):
    t = get("https://query1.finance.yahoo.com/v8/finance/chart/%s?range=%s&interval=1d" % (urllib.request.quote(sym), rng))
    r = json.loads(t)["chart"]["result"][0]
    out = {}
    for ts, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]):
        if c is not None:
            out[datetime.fromtimestamp(ts, timezone(timedelta(hours=9))).date().isoformat()] = float(c)
    return out


def ffill_to(days, m):
    """날짜→값 딕셔너리를 거래일에 맞춰 앞의 값으로 채움(첫 관측 이전은 None)."""
    ks = sorted(m); out = []; j = 0; cur = None
    for d in days:
        while j < len(ks) and ks[j] <= d:
            cur = m[ks[j]]; j += 1
        out.append(cur)
    return out


def rsi_series(close, n=14):
    out = [None] * len(close)
    if len(close) <= n:
        return out
    g = [max(close[i] - close[i - 1], 0) for i in range(1, len(close))]
    l = [max(close[i - 1] - close[i], 0) for i in range(1, len(close))]
    ag = sum(g[:n]) / n; al = sum(l[:n]) / n
    out[n] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    for i in range(n + 1, len(close)):
        ag = (ag * (n - 1) + g[i - 1]) / n; al = (al * (n - 1) + l[i - 1]) / n
        out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def stock_stats(series_list, days, w=252):
    """종목 전체의 52주 신고가·신저가 종목 수, 상승·하락 종목 수, 대상 종목 수(날짜별)."""
    from collections import deque
    n = len(days)
    hi = [0] * n; lo = [0] * n; tot = [0] * n; adv = [0] * n; dec = [0] * n; tr = [0] * n
    for s in series_list:
        a = []; last = None
        for d in days:
            v = s.get(d)
            if v is not None:
                last = v
            a.append(last)
        dh = deque(); dl = deque(); cnt = 0
        for i, v in enumerate(a):
            if v is None:
                continue
            cnt += 1
            while dh and dh[0][0] <= i - w:
                dh.popleft()
            while dl and dl[0][0] <= i - w:
                dl.popleft()
            while dh and dh[-1][1] <= v:
                dh.pop()
            while dl and dl[-1][1] >= v:
                dl.pop()
            dh.append((i, v)); dl.append((i, v))
            if cnt >= 200:
                tot[i] += 1
                if v >= dh[0][1]:
                    hi[i] += 1
                if v <= dl[0][1]:
                    lo[i] += 1
            if i >= 1:
                c0 = s.get(days[i]); p0 = s.get(days[i - 1])
                if c0 is not None and p0 is not None:
                    tr[i] += 1
                    if c0 > p0:
                        adv[i] += 1
                    elif c0 < p0:
                        dec[i] += 1
    return hi, lo, tot, adv, dec, tr


def hy_stage(h_dates, h_vals):
    """고점 신호 ⑤와 같은 3단계: 30일선 위(1차) → 60일선 위 2거래일(2차) → 3개월 저점 +40bp·30일선 위(3차)."""
    res = {}
    for k in range(len(h_vals)):
        v = h_vals[k]
        if k < 62:
            continue
        m30 = sum(h_vals[k - 29:k + 1]) / 30; m60 = sum(h_vals[k - 59:k + 1]) / 60
        m60p = sum(h_vals[k - 60:k]) / 60
        low63 = min(h_vals[k - 62:k + 1])
        two = v > m60 and h_vals[k - 1] > m60p
        if v > m30 and v - low63 >= 0.40:
            sc, st = 100, "3차"
        elif v > m30 and two:
            sc, st = 67, "2차"
        elif v > m30:
            sc, st = 34, "1차"
        else:
            sc, st = 0, "해제"
        res[h_dates[k]] = (sc, st, round(m30, 2), round(low63, 2), round(m60, 2))
    return res


T0 = time.time()


def stage(name):
    diag.setdefault("t", {})[name] = round(time.time() - T0)
    print("stage", name, round(time.time() - T0), flush=True)
    try:   # 도중에 시간 제한으로 끊기면 어디까지 했는지 남도록(성공하면 지워짐)
        json.dump({"progress": name, "diag": diag}, open("kospi_heat_err.json", "w", encoding="utf-8"), ensure_ascii=False, default=str)
    except Exception:
        pass


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "kospi_heat.json"
    K = kospi_daily()
    days = sorted(K)[-NDAYS:]
    n = len(days)
    close = [K[d]["close"] for d in days]
    value = [K[d]["value"] for d in days]
    ind = [K[d]["ind"] for d in days]
    frn = [K[d].get("frn") for d in days]
    diag["kospi"] = [days[0], days[-1], n]; stage("kospi")

    # 레버리지·인버스 ETF 거래대금
    lev = [0.0] * n; inv = [0.0] * n; etf_ok = True
    try:
        for codes, arr in ((LEV, lev), (INV, inv)):
            for c in codes:
                m = etf_value(c)
                for i, d in enumerate(days):
                    arr[i] += m.get(d, 0.0)
    except Exception as e:
        etf_ok = False; diag["etf"] = repr(e)[:200]

    # 시장 폭: 시가총액 상위 200종목의 20일 수익률 중앙값
    med20 = [None] * n; series = []; top_list = []
    try:
        codes = top_codes(200)
        series = []
        for c in codes:
            try:
                series.append(fchart(c))
            except Exception:
                pass
            time.sleep(0.15)
        diag["breadth_stocks"] = len(series)
        top_list = codes
        for i in range(20, n):
            d0, d1 = days[i - 20], days[i]
            rs = sorted(s[d1] / s[d0] - 1 for s in series if d0 in s and d1 in s and s[d0] > 0)
            if len(rs) >= 50:
                m = len(rs) // 2
                med20[i] = rs[m] if len(rs) % 2 else (rs[m - 1] + rs[m]) / 2
    except Exception as e:
        diag["breadth"] = repr(e)[:200]

    stage("breadth")
    # 공포·탐욕 지수용 유니버스: 코스피 상위 200 + 코스닥 상위 150(코스피200·코스닥150 대용 350종목)
    series_all = list(series)
    try:
        for c in top_codes_mkt("KOSDAQ", 150):
            try:
                series_all.append(fchart(c))
            except Exception:
                pass
            time.sleep(0.15)
    except Exception as e:
        diag["kosdaq_stocks"] = repr(e)[:200]
    diag["universe"] = len(series_all)
    try:
        bond_px = fchart("114260")      # KODEX 국고채3년
    except Exception as e:
        bond_px = {}; diag["bond"] = repr(e)[:200]
    try:
        fx = yahoo_daily("KRW=X")
    except Exception as e:
        fx = {}; diag["fx"] = repr(e)[:200]
    try:
        hy_raw = fred_daily("BAMLH0A0HYM2")
    except Exception as e:
        hy_raw = {}; diag["hy"] = repr(e)[:200]
    try:   # FRED 가 일시적으로 막히면(403 등) 마지막 성공 값 캐시를 쓴다
        if len(hy_raw) > 70:
            json.dump(hy_raw, open("hy_cache.json", "w", encoding="utf-8"), ensure_ascii=False, sort_keys=True)
        else:
            hy_raw = {**json.load(open("hy_cache.json", encoding="utf-8")), **hy_raw}
            diag["hy_cache"] = "used"
    except Exception as e:
        diag["hy_cache"] = repr(e)[:80]
    try:
        man = json.load(open("hy_manual.json", encoding="utf-8")).get("values", {})
        for k, v in man.items():
            hy_raw[k] = float(v)
    except Exception as e:
        diag["hy_manual"] = repr(e)[:120]
    try:
        kr10 = json.load(open("tape_hist.json", encoding="utf-8"))["_ecos"]["010210000"]
    except Exception as e:
        kr10 = {}; diag["kr10"] = repr(e)[:200]
    stage("extra")
    credit, credit_last = credit_series(days)
    try:
        KQ = kosdaq_close()
    except Exception as e:
        KQ = {}; diag["kosdaq"] = repr(e)[:200]
    kq = [KQ.get(d) for d in days]
    for i in range(1, n):
        if kq[i] is None:
            kq[i] = kq[i - 1]
    # 실제 시가총액(오늘, 네이버 전 종목 합산) → 과거는 지수 비율로 되돌려 계산
    cap_ks = cap_kq = None
    try:
        cap_ks = naver_total_cap("KOSPI"); cap_kq = naver_total_cap("KOSDAQ")
    except Exception as e:
        diag["cap"] = repr(e)[:200]
    capK = [cap_ks * close[i] / close[-1] if cap_ks else None for i in range(n)]
    capQ = [cap_kq * kq[i] / kq[-1] if (cap_kq and kq[i] and kq[-1]) else None for i in range(n)]

    # 밸류에이션: 네이버 상위 200종목 합산 PBR 을 오늘 값으로 기록에 덧붙임
    try:
        pbr_now = naver_pbr(top_list[:200]) if top_list else None
        if pbr_now:
            v = json.load(open("kospi_valuation.json", encoding="utf-8"))
            lst = [p for p in v["pbr"] if p["date"] != days[-1]]
            lst.append({"date": days[-1], "value": round(pbr_now, 3), "src": "네이버 시총 상위 200종목 합산(자동)"})
            v["pbr"] = sorted(lst, key=lambda p: p["date"])
            json.dump(v, open("kospi_valuation.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            diag["pbr_now"] = round(pbr_now, 3)
    except Exception as e:
        diag["pbr"] = repr(e)[:200]
    stage("caps_pbr")
    per, per_last, ref = valuation_series(days, close, "per", 45)
    pbr, pbr_last, _ = valuation_series(days, close, "pbr", 200)

    # 파생 지표
    def ret(k, i):
        return close[i] / close[i - k] - 1 if i >= k else None
    ma200 = [sum(close[i - 199:i + 1]) / 200 if i >= 199 else None for i in range(n)]
    gap200 = [close[i] / ma200[i] - 1 if ma200[i] else None for i in range(n)]
    r60 = [ret(60, i) for i in range(n)]
    r20 = [ret(20, i) for i in range(n)]
    dr = [None] + [close[i] / close[i - 1] - 1 for i in range(1, n)]
    vol20 = [None] * n
    for i in range(21, n):
        w = dr[i - 19:i + 1]; mu = sum(w) / 20
        vol20[i] = math.sqrt(sum((x - mu) ** 2 for x in w) / 19) * math.sqrt(252)
    turn20 = [sum(value[i - 19:i + 1]) / 20 / capK[i] if i >= 19 and capK[i] else None for i in range(n)]
    ind20 = [None] * n
    for i in range(19, n):
        w = ind[i - 19:i + 1]
        if all(x is not None for x in w) and capK[i]:
            ind20[i] = sum(w) / capK[i]
    levsh = [None] * n
    if etf_ok:
        for i in range(4, n):
            a2, b2 = sum(lev[i - 4:i + 1]), sum(inv[i - 4:i + 1])
            levsh[i] = a2 / (a2 + b2) if a2 + b2 > 0 else None
    gapb = [r20[i] - med20[i] if (r20[i] is not None and med20[i] is not None) else None for i in range(n)]
    # 시장 폭 악화: 상위 200종목 중 60일선 위 종목 비율의 20거래일 감소폭(지수 20일 수익률이 플러스일 때만)
    above60 = [None] * n
    if series:
        for i in range(60, n):
            win = days[i - 59:i + 1]; cnt = tot = 0
            for sd in series:
                vals = [sd.get(d) for d in win]
                if all(vals):
                    tot += 1; cnt += vals[-1] > sum(vals) / 60
            above60[i] = cnt / tot if tot >= 50 else None
    bdet = [above60[i - 20] - above60[i] if i >= 80 and above60[i] is not None and above60[i - 20] is not None else None for i in range(n)]
    # 신용융자
    cr60 = [credit[i] / credit[i - 60] - 1 if i >= 60 and credit[i] and credit[i - 60] else None for i in range(n)]
    cr_score = [None if v is None else round(max(0, min(100, 50 + v * 250)), 1) for v in cr60]
    cratio = [credit[i] * 1e12 / (capK[i] + capQ[i]) if credit[i] and capK[i] and capQ[i] else None for i in range(n)]
    # 기업이익 괴리: 60일 주가 수익률 − 60일 선행 EPS 변화율(EPS = 지수 ÷ 선행 PER)
    eps = [close[i] / per[i] if per[i] else None for i in range(n)]
    egap = [r60[i] - (eps[i] / eps[i - 60] - 1) if i >= 60 and r60[i] is not None and eps[i] and eps[i - 60] else None for i in range(n)]

    def clip_score(v, slope):
        return None if v is None else round(max(0, min(100, 50 + v * slope)), 1)

    p_vol = pct_series(vol20)
    s_vol = [None if p_vol[i] is None or r60[i] is None else round(p_vol[i] * max(0.0, min(1.0, r60[i] / 0.15)), 1) for i in range(n)]
    p_ind = pct_series(ind20)
    s_ind = [None if p_ind[i] is None or r60[i] is None else (p_ind[i] if r60[i] > 0 else 0.0) for i in range(n)]
    p_bdet = pct_series(bdet)
    s_bdet = [None if p_bdet[i] is None or r20[i] is None else (p_bdet[i] if r20[i] > 0 else 0.0) for i in range(n)]
    rf = ref or {}
    P1 = lambda x: pct_series(x, 250, 120)
    P5 = pct_series
    inv_ = lambda a: [None if v is None else round(100 - v, 1) for v in a]

    def clip(v):
        return None if v is None else round(max(0.0, min(100.0, v)), 1)

    def avg_k(arr, k):
        out = [None] * n
        for i in range(k - 1, n):
            w = arr[i - k + 1:i + 1]
            if all(x is not None for x in w):
                out[i] = sum(w) / k
        return out

    # ---- 추가 파생 지표 ----
    rsi = rsi_series(close)
    hi_c, lo_c, tot_c, adv_c, dec_c, tr_c = stock_stats(series_all, days)
    hi_ratio = [hi_c[i] / tot_c[i] if tot_c[i] >= 100 else None for i in range(n)]
    lo_ratio = [lo_c[i] / tot_c[i] if tot_c[i] >= 100 else None for i in range(n)]
    str_raw = [hi_ratio[i] - lo_ratio[i] if hi_ratio[i] is not None else None for i in range(n)]
    str5 = avg_k(str_raw, 5)
    bd_raw = [(adv_c[i] - dec_c[i]) / tr_c[i] if tr_c[i] >= 100 else None for i in range(n)]
    bd10 = avg_k(bd_raw, 10)

    def sma(k):
        return [sum(close[i - k + 1:i + 1]) / k if i >= k - 1 else None for i in range(n)]
    ma20, ma60, ma120, ma125 = sma(20), sma(60), sma(120), sma(125)
    mom = [close[i] / ma125[i] - 1 if ma125[i] else None for i in range(n)]
    bondr = ffill_to(days, bond_px) if bond_px else [None] * n
    bond20 = [bondr[i] / bondr[i - 20] - 1 if i >= 20 and bondr[i] and bondr[i - 20] else None for i in range(n)]
    safe = [r20[i] - bond20[i] if r20[i] is not None and bond20[i] is not None else None for i in range(n)]
    fo20 = [None] * n
    for i in range(19, n):
        w = frn[i - 19:i + 1]
        if all(x is not None for x in w) and capK[i]:
            fo20[i] = sum(w) / capK[i]
    fxv = ffill_to(days, fx) if fx else [None] * n
    fx20 = [fxv[i] / fxv[i - 20] - 1 if i >= 20 and fxv[i] and fxv[i - 20] else None for i in range(n)]
    k10 = ffill_to(days, kr10) if kr10 else [None] * n
    erp = [(100.0 / per[i] - k10[i]) if per[i] and k10[i] is not None else None for i in range(n)]
    roe_pbr = [0.09 * per[i] if per[i] else None for i in range(n)]   # = PBR ÷ (ROE ÷ 9%), ROE = PBR ÷ 선행 PER
    eps60 = [eps[i] / eps[i - 60] - 1 if i >= 60 and eps[i] and eps[i - 60] else None for i in range(n)]
    vch10 = [vol20[i] / vol20[i - 10] - 1 if i >= 31 and vol20[i] and vol20[i - 10] else None for i in range(n)]
    below = [None] * n
    for i in range(n):
        if ma20[i] and ma60[i] and ma120[i] and ma200[i]:
            below[i] = sum(1 for m in (ma20[i], ma60[i], ma120[i], ma200[i]) if close[i] < m)
    hd = sorted(hy_raw); hv = [hy_raw[d] for d in hd]
    hs = hy_stage(hd, hv) if len(hv) > 70 else {}
    hy_al = ffill_to(days, hs) if hs else [None] * n
    hy_val = ffill_to(days, hy_raw) if hy_raw else [None] * n
    hy_sc = [None if t is None else t[0] for t in hy_al]
    hy_stg = [None if t is None else t[1] for t in hy_al]
    if hd:
        diag["hy_last"] = [hd[-1], hv[-1], hs.get(hd[-1])]
        if len(hv) >= 63:
            print("HY", hd[-1], hv[-1], "m30", round(sum(hv[-30:]) / 30, 3), "m60", round(sum(hv[-60:]) / 60, 3), "low63", min(hv[-63:]), "last6", list(zip(hd[-6:], hv[-6:])), flush=True)
    NA = [None] * n
    # 외국인 선물 순매수(억원): 기록 파일(kospi_futures.json) 기반, 5거래일 연속 값이 있을 때만 5일 누적
    fut5 = [None] * n
    try:
        fh = {x["date"]: float(x["foreign"]) for x in json.load(open("kospi_futures.json", encoding="utf-8"))["history"]}
        for i in range(4, n):
            w = [fh.get(days[k]) for k in range(i - 4, i + 1)]
            if all(v is not None for v in w):
                fut5[i] = sum(w)
        diag["fut_days"] = len(fh)
    except Exception as e:
        diag["futures"] = repr(e)[:120]

    heat = [
        ("gap200", "가격", "장기 추세 이격", "200일선 대비 이격률(5년 백분위).", 10, gap200, P5(gap200), "pct"),
        ("r60", "가격", "상승 속도", "60일 수익률(5년 백분위).", 10, r60, P5(r60), "pct"),
        ("rsi", "가격", "RSI(14일)", "코스피 RSI 14일(5년 백분위). 70 이상이면 단기 과열로 봅니다.", 5, rsi, P5(rsi), "rsi"),
        ("credit", "투기", "신용융자 잔고 증가율", "신용거래융자 잔고 60거래일 증가율. 0% = 50점, +20% 이상 = 100점, -20% 이하 = 0점.", 7.5, cr60, cr_score, "pct"),
        ("cratio", "투기", "신용융자/시가총액", "신용거래융자 잔고 ÷ 코스피·코스닥 시가총액. 2020~2025년 평균 0.77%를 50점으로 한 정규분포 근사(0.57~0.97%를 5~95%).", 7.5, cratio, [norm_score(v, rf.get("credit_ratio")) for v in cratio], "pct2"),
        ("lev", "투기", "레버리지 ETF 선호도", "레버리지 ETF 거래대금 ÷ (레버리지+인버스) 5일 합(5년 백분위).", 5, levsh, P5(levsh), "pct1"),
        ("cdep", "투기", "신용융자/고객예탁금", "고객예탁금 일별 자료를 GitHub 서버에서 받을 수 없어 반영하지 못합니다(이 지표를 뺀 나머지 배점으로 환산).", 5, NA, NA, "na"),
        ("per", "가치", "12개월 선행 PER", "FnGuide 기준 보도 값(사이 날짜는 선행 EPS 보간). 10년 평균 10.25배·분포 8.6~12.2배 기준 정규분포 근사 백분위.", 8, per, [norm_score(v, rf.get("per")) for v in per], "x"),
        ("pbrroe", "가치", "ROE 고려 PBR", "PBR ÷ (ROE ÷ 요구수익률 9%). ROE를 PBR ÷ 선행 PER로 역산해 선행 PER과 같은 방향으로 움직입니다. 1배 근처가 보통(0.77~1.10배를 5~95%로 본 정규분포 근사).", 5, roe_pbr, [norm_score(v, {"mean": 0.92, "lo": 0.77, "hi": 1.10}) for v in roe_pbr], "x"),
        ("erp", "가치", "주식 위험 프리미엄(ERP)", "선행 이익수익률(100÷선행 PER) − 국고채 10년 금리. 낮을수록 과열(한국은행 일별 금리가 있는 약 2년 안에서의 백분위, 낮을수록 높은 점수).", 7, erp, inv_(P5(erp)), "pp2"),
        ("egap", "가치", "주가 상승률과 EPS 증가율 괴리", "60일 주가 수익률 − 60일 선행 EPS 변화율. 0%p = 50점, +20%p 이상 = 100점(주가가 이익보다 빨리 오름).", 5, egap, [clip_score(v, 250) for v in egap], "pp"),
        ("above60", "시장 참여도", "60일선 상회 종목 비율", "시가총액 상위 200종목 중 종가가 60일선 위인 비율(5년 백분위).", 10, above60, P5(above60), "pct1"),
        ("hi52", "시장 참여도", "52주 신고가 종목 비율", "코스피 상위 200 + 코스닥 상위 150종목 중 52주 신고가 종목 비율(5년 백분위).", 5, hi_ratio, P5(hi_ratio), "pct1"),
        ("turn", "투자 심리", "거래 회전율", "거래대금 20일 평균 ÷ 코스피 시가총액(5년 백분위).", 5, turn20, P5(turn20), "pct2"),
        ("ind", "투자 심리", "개인 추격매수 강도", "상승장(60일 수익률 플러스) 개인 순매수 20일 누적 ÷ 시가총액(5년 백분위). 하락장 물타기는 0점.", 5, ind20, s_ind, "ind"),
    ]
    W7 = 100.0 / 7
    fg = [
        ("mom", "", "시장 모멘텀", "KOSPI 종가가 125일 이동평균에서 벗어난 정도. 평균을 크게 웃돌면 탐욕, 밑돌면 공포.", W7, mom, P1(mom), "pct"),
        ("str", "", "주가 강도", "유니버스(KOSPI 상위 200+KOSDAQ 상위 150, 350종목 대용) 중 52주 신고가 종목 비율에서 신저가 비율을 뺀 값의 5일 평균.", W7, str5, P1(str5), "pp"),
        ("brd", "", "시장 폭", "유니버스 상승 종목 비율에서 하락 종목 비율을 뺀 값의 10일 평균. 소수 대형주만 오르는 장은 낮게 나옵니다.", W7, bd10, P1(bd10), "pp"),
        ("vol", "", "변동성 (실현변동성 대용)", "KOSPI 20일 실현변동성(연율). 높을수록 공포. VKOSPI 일별 자료가 아직 200일치가 안 돼 실현변동성으로 대신합니다.", W7, vol20, inv_(P1(vol20)), "pct1"),
        ("safe", "", "안전자산 수요", "KOSPI 20일 수익률에서 국고채 3년 ETF(KODEX 국고채3년) 20일 수익률을 뺀 값. 채권이 주식을 이기면 공포.", W7, safe, P1(safe), "pp"),
        ("frn", "", "외국인 수급", "KOSPI 외국인 순매수 20일 누적 금액. 1년 범위에서 순매수가 두터울수록 탐욕.", W7, fo20, P1(fo20), "ind"),
        ("lev", "", "레버리지 선호", "레버리지 ETF 거래대금 ÷ (레버리지+인버스 ETF 거래대금), 5일 합산. 개인의 방향성 베팅 강도.", W7, levsh, P1(levsh), "pct1"),
    ]
    risk = [
        ("rbd", "", "시장 폭 약화", "지수 상승에도 상승 종목 감소: 시총 상위 200종목 중 60일선 위 종목 비율의 20거래일 감소폭(5년 백분위). 지수 20일 수익률이 플러스일 때만 반영.", 20, bdet, s_bdet, "pp"),
        ("rfo", "", "외국인 현물 수급", "지속적 순매도: 외국인 순매수 20일 누적 ÷ 시가총액을 5년 백분위로 보고, 순매도가 클수록 높게.", 15, fo20, inv_(P5(fo20)), "ind"),
        ("rft", "", "외국인 선물 수급", "외국인 코스피200 선물 5거래일 누적 순매수(KRX 확인 값을 kospi_futures.json 에 기록, 5일 연속 값이 있을 때만 계산). -20,000억원 이하 = 100점, +20,000억원 이상 = 0점.", 10, fut5, [None if v is None else clip(50 - v / 400) for v in fut5], "fut"),
        ("reps", "", "12개월 선행 EPS 변화", "이익 전망 하락: 선행 EPS(지수÷선행 PER)의 60거래일 변화율. +12.5% 이상 = 0점, -12.5% 이하 = 100점.", 15, eps60, [None if v is None else clip(50 - v * 400) for v in eps60], "pct"),
        ("rtr", "", "코스피 추세 이탈", "종가가 20·60·120·200일선 아래에 있는 선의 수 × 25점.", 15, below, [None if v is None else v * 25 for v in below], "cnt"),
        ("rvk", "", "변동성 변화", "KOSPI 20일 실현변동성의 10거래일 변화율(5년 백분위). VKOSPI 일별 자료가 부족해 실현변동성으로 대신합니다.", 10, vch10, P5(vch10), "pct"),
        ("rfx", "", "원·달러 환율 변화", "원/달러 20거래일 변화율(5년 백분위). 원화 약세일수록 높게.", 5, fx20, P5(fx20), "pct"),
        ("rhy", "", "미국 하이일드 스프레드", "신용 위험 확대: 하이일드 OAS 3단계(30일선 위 1차 34점 → 60일선 위 2거래일 2차 67점 → 3개월 저점 +40bp 3차 100점, 30일선 아래 0점). FRED 일별 값에 사용자가 알려 준 ICE 값을 덧붙임.", 10, hy_val, hy_sc, "hy"),
    ]
    stage("scores")

    def agg(cs, mind):
        sc = [None] * n
        for i in range(n):
            num = den = 0.0
            for c in cs:
                v = c[6][i]
                if v is not None:
                    num += v * c[4]; den += c[4]
            if den >= mind:
                sc[i] = round(num / den, 1)
        return sc
    sc_h = agg(heat, 60); sc_f = agg(fg, 5 * W7 - 1); sc_r = agg(risk, 60)
    last = max(i for i in range(n) if sc_h[i] is not None)

    def back(arr, k):
        j = last - k
        v = arr[j] if j >= 0 else None
        return None if v is None else round(v)

    def fmt(kind, v, i):
        if v is None:
            return "·"
        if kind == "pct":
            return "%+.2f%%" % (v * 100)
        if kind == "pct1":
            return "%.1f%%" % (v * 100)
        if kind == "pct2":
            return "%.2f%%" % (v * 100)
        if kind == "x":
            return "%.2f배" % v
        if kind == "pp":
            return "%+.2f%%p" % (v * 100)
        if kind == "pp2":
            return "%.2f%%p" % v
        if kind == "rsi":
            return "%.1f" % v
        if kind == "cnt":
            return "%d/4개선 아래" % v
        if kind == "hy":
            return "%.2f%%p · %s" % (v, hy_stg[i] if hy_stg[i] else "·")
        if kind == "ind":
            return "{:+,.0f}억원".format(v * capK[i] / 1e8)
        if kind == "fut":
            return "{:+,.0f}억원(5일)".format(v)
        return str(v)

    def pack(cs, sc):
        present = [c for c in cs if c[6][last] is not None]
        den = sum(c[4] for c in present) or 1.0
        outs = []
        for key, area, nm, desc, w, raw, s_, kind in cs:
            cur = s_[last]
            o = {"key": key, "area": area, "name": nm, "desc": desc, "weight": round(w, 1), "na": kind == "na" or cur is None,
                 "value": "데이터 없음" if (kind == "na" or (kind == "fut" and raw[last] is None)) else fmt(kind, raw[last], last),
                 "score": None if cur is None else round(cur),
                 "points": None if cur is None else round(cur * w / den, 1),
                 "d1": back(s_, 1), "w1": back(s_, 5), "m1": back(s_, 21),
                 "spark": [None if v is None else round(v) for v in s_[max(0, last - 249):last + 1]]}
            outs.append(o)
        return outs, den

    comps_h, den_h = pack(heat, sc_h)
    comps_f, den_f = pack(fg, sc_f)
    comps_r, den_r = pack(risk, sc_r)
    TOTW = sum(c[4] for c in heat)
    cs = sc_h[last]
    peak20 = max(v for v in sc_h[max(0, last - 20):last + 1] if v is not None)
    max20 = peak20
    if cs >= 75 and max20 >= 85 and cs <= max20 - 12:
        state, sig = "과열 꺾임 경고", "과열권 안에서 20거래일 고점(%d) 대비 %d점 하락: 비중 축소 준비, 60일선 이탈이 겹치면 매도 관점" % (round(max20), round(max20 - cs))
    elif cs >= 75:
        state, sig = "과열", "과열권 유지: 보유하되 신규 매수 축소, 트레일링 스탑 상향"
    elif peak20 >= 75:
        state, sig = "과열권 이탈", "최근 20거래일 안에 75 이상에서 내려옴: 매도 관점"
    elif cs >= 50:
        state, sig = "과열 주의", "50~75: 추세는 뜨겁지만 과열권 아님"
    elif cs >= 25:
        state, sig = "낮음", "25~50: 과열과 거리가 있음"
    else:
        state, sig = "냉각", "25 미만: 과열 신호 없음, 바닥 신호와 함께 분할 매수 검토"

    def fg_state(v):
        if v is None:
            return "·", ""
        if v < 25:
            return "극단적 공포", "25 미만: 투매 구간. 바닥 신호와 함께 확인되면 분할 매수 검토"
        if v < 45:
            return "공포", "25~45: 불안한 장. 서두르지 말고 바닥 신호를 기다림"
        if v < 55:
            return "중립", "45~55: 한쪽으로 기울지 않음"
        if v < 75:
            return "탐욕", "55~75: 낙관 우세. 추격 매수는 신중"
        return "극단적 탐욕", "75 이상: 과열 심리. 신규 매수 자제, 이익 실현 준비"

    def rk_state(v):
        if v is None:
            return "·", ""
        if v >= 70:
            return "높음", "70 이상: 고점 위험 높음. 비중 축소 우선"
        if v >= 50:
            return "경계", "50~70: 위험이 쌓이는 중. 신규 매수 보류, 비중 점검"
        if v >= 30:
            return "보통", "30~50: 뚜렷한 고점 신호 없음"
        return "낮음", "30 미만: 고점 위험 낮음"

    def hist_of(sc, k=250, with_k=False):
        out = []
        for i in range(max(0, last - k + 1), last + 1):
            if sc[i] is None:
                continue
            row = {"d": days[i], "s": sc[i]}
            if with_k and close[i] is not None:
                row["k"] = close[i]
            out.append(row)
        return out
    fgs, fgsig = fg_state(sc_f[last]); rks, rksig = rk_state(sc_r[last])

    X = sc_h[last]; Y = sc_r[last]
    zone = act = det = None
    if Y is not None:
        if Y >= 70 and X >= 70:
            zone, act, det = "매도 구간", "적극적 비중 축소", "과열과 고점 위험이 함께 높음. 주식 비중을 크게 줄이고(매도 관점) 반등마다 정리."
        elif Y >= 70:
            zone, act, det = "방어적 대응", "비중 축소·방어적 운용", "과열은 아니지만 고점 위험이 높음. 신규 매수 중단, 약한 종목부터 정리하고 현금 확보."
        elif X >= 70 and Y < 50:
            zone, act, det = "추세 유지", "보유·트레일링 스탑", "뜨겁지만 위험 신호는 약함. 보유하되 추격 매수는 금지, 손절선을 올림."
        elif X < 25 and Y < 50:
            zone, act, det = "매수 검토", "분할 매수 검토", "과열이 식었고 고점 위험도 낮음. 바닥 신호와 함께 확인되면 3~4회로 나눠 매수."
        elif Y >= 50:
            zone, act, det = "경계", "신규 매수 보류·비중 점검", "고점 위험이 50~70. 비중을 점검하고 약한 종목 위주로 줄일 준비."
        else:
            zone, act, det = "중립", "관망·기존 비중 유지", "뚜렷한 신호 없음. 기존 비중을 유지하고 신호를 기다림."
    trail = [{"d": days[i], "x": sc_h[i], "y": sc_r[i]} for i in range(max(0, last - 19), last + 1) if sc_h[i] is not None and sc_r[i] is not None]
    hist = [{"d": days[i], "s": sc_h[i], "k": close[i]} for i in range(max(0, last - 1249), last + 1) if sc_h[i] is not None]
    events, prev = [], None
    for p in hist:
        a = p["s"] >= 75
        if prev is not None and a != prev:
            events.append({"d": p["d"], "type": "진입" if a else "이탈", "s": p["s"], "k": p["k"]})
        prev = a
    data = {
        "updated": datetime.now(KST).strftime("%Y-%m-%dT%H:%M+09:00"),
        "asof": days[last], "label": days[last][5:].replace("-", "/"),
        "score": round(cs), "state": state, "signal": sig,
        "d1": back(sc_h, 1), "w1": back(sc_h, 5), "m1": back(sc_h, 21),
        "kospi": close[last],
        "components": comps_h,
        "history": hist,
        "events": events[-8:],
        "credit_last": None if not credit_last else {"date": credit_last[0].isoformat(), "value": credit_last[1]},
        "per_last": per_last, "pbr_last": pbr_last, "total_weight": TOTW,
        "caps": {"kospi": cap_ks, "kosdaq": cap_kq},
        "notes": "15개 지표·100점 배점(가격 25, 투기 25, 가치 25, 시장 참여도 15, 투자 심리 10). 각 지표를 0~100점으로 매긴 뒤 배점만큼 반영하며, 자료를 받을 수 없는 지표(신용융자/고객예탁금)는 빼고 나머지 배점으로 환산한다. 백분위는 최근 5년(1,250거래일) 기준이고, PER·PBR·신용 비율은 과거 일별 자료가 없어 장기 평균·범위 기준 정규분포 근사, 신용 증가율·기업이익 괴리는 구간 점수다. 시가총액은 오늘 네이버 전 종목 합산 값을 지수 비율로 과거에 되돌려 쓰고(상장·증자 효과 제외), 시장 폭·신고가 비율은 현재 시가총액 상위 종목 기준(생존 편향). 신용융자·PER·PBR 보도 값은 사이 날짜를 보간한다.",
        "fg": {"score": None if sc_f[last] is None else round(sc_f[last]), "state": fgs, "signal": fgsig,
               "d1": back(sc_f, 1), "w1": back(sc_f, 5), "m1": back(sc_f, 21), "components": comps_f, "history": hist_of(sc_f, 375, True),
               "notes": "7개 지표를 각각 최근 1년(250거래일) 안에서 몇 백분위인지 0~100점으로 바꿔 같은 비중으로 평균(25 미만 극단적 공포, 25~45 공포, 45~55 중립, 55~75 탐욕, 75 이상 극단적 탐욕). 유니버스는 현재 시가총액 상위 코스피 200+코스닥 150종목이라 생존 편향이 있다."},
        "risk": {"score": None if sc_r[last] is None else round(sc_r[last]), "state": rks, "signal": rksig,
                 "d1": back(sc_r, 1), "w1": back(sc_r, 5), "m1": back(sc_r, 21), "components": comps_r, "history": hist_of(sc_r),
                 "notes": "8개 지표·100점 배점(시장 폭 20, 외국인 현물 15, 외국인 선물 10, 선행 EPS 15, 추세 이탈 15, 변동성 10, 환율 5, 하이일드 10). 점수가 높을수록 고점 위험이 큼(30 미만 낮음, 30~50 보통, 50~70 경계, 70 이상 높음). 외국인 선물 수급은 KRX 로그인 자료라 기록 파일에 5거래일 연속 값이 있을 때만 반영하고, 없으면 빼고 나머지 배점으로 환산한다."},
        "matrix": {"x": None if X is None else round(X), "y": None if Y is None else round(Y), "zone": zone, "action": act, "detail": det, "trail": trail},
        "diag": diag,
    }
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    import os
    if os.path.exists("kospi_heat_err.json"):
        os.remove("kospi_heat_err.json")
    print(data["asof"], "heat", data["score"], "fg", data["fg"]["score"], "risk", data["risk"]["score"], zone,
          [(c["key"], c["score"]) for c in comps_h + comps_f + comps_r], diag)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        json.dump({"error": traceback.format_exc()[-3000:], "diag": diag, "at": datetime.now(KST).isoformat()},
                  open("kospi_heat_err.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        raise
