"""한국 주식시장(코스피) 과열도 지수 → kospi_heat.json

8개 지표를 각각 0(냉각)~100(과열) 점수로 바꾸고 가중 평균한다.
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
                  "ind": r.get("individualStraightPurchasePrice")}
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


def pct_series(x, valid=None):
    """각 시점 t의 값이 직전 WIN 거래일(자신 포함) 안에서 몇 백분위인지. 표본이 MINWIN 미만이면 None."""
    out = [None] * len(x)
    for t, v in enumerate(x):
        if v is None:
            continue
        lo = max(0, t - WIN + 1)
        win = [w for w in x[lo:t + 1] if w is not None]
        if len(win) < MINWIN:
            continue
        less = sum(1 for w in win if w < v); eq = sum(1 for w in win if w == v)
        out[t] = round(100.0 * (less + 0.5 * eq) / len(win), 1)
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

    # (키, 영역, 이름, 설명, 배점, 원값, 점수 0~100, 표시 형식)
    comps = [
        ("gap200", "가격", "장기 추세 이격", "200일선 대비 이격률(5년 백분위).", 10, gap200, pct_series(gap200), "pct"),
        ("r60", "가격", "상승 속도", "60일 수익률(5년 백분위).", 10, r60, pct_series(r60), "pct"),
        ("vol", "가격", "상승장 변동성", "20일 변동성 백분위 × 상승률 가중(60일 수익률 0% → 0배, +15% 이상 → 1배).", 5, vol20, s_vol, "pct1"),
        ("credit", "투기", "신용융자 증가율", "신용거래융자 잔고 60거래일 증가율. 0% = 50점, +20% 이상 = 100점, -20% 이하 = 0점.", 10, cr60, cr_score, "pct"),
        ("cratio", "투기", "신용융자 잔고 비율", "신용거래융자 잔고 ÷ 코스피·코스닥 시가총액. 2020~2025년 평균 0.77%를 50점으로 한 정규분포 근사(0.57~0.97%를 5~95%).", 10, cratio, [norm_score(v, rf.get("credit_ratio")) for v in cratio], "pct2"),
        ("lev", "투기", "레버리지 선호", "레버리지 ETF 거래대금 ÷ (레버리지+인버스) 5일 합(5년 백분위).", 5, levsh, pct_series(levsh), "pct1"),
        ("per", "가치", "12개월 선행 PER", "FnGuide 기준 보도 값(사이 날짜는 선행 EPS 보간). 10년 평균 10.25배·분포 8.6~12.2배 기준 정규분포 근사 백분위.", 10, per, [norm_score(v, rf.get("per")) for v in per], "x"),
        ("pbr", "가치", "PBR", "후행 PBR(한국거래소 보도 값 + 네이버 상위 200종목 합산). 1.0배·0.8~1.2배 기준 정규분포 근사 백분위.", 5, pbr, [norm_score(v, rf.get("pbr")) for v in pbr], "x"),
        ("egap", "가치", "기업이익 괴리", "60일 주가 수익률 − 60일 선행 EPS 변화율. 0%p = 50점, +20%p 이상 = 100점(주가가 이익보다 빨리 오름).", 5, egap, [clip_score(v, 250) for v in egap], "pp"),
        ("breadth", "시장 구조", "지수·종목 괴리", "KOSPI 20일 수익률 − 시가총액 상위 200종목 20일 수익률 중앙값(5년 백분위).", 10, gapb, pct_series(gapb), "pp"),
        ("bdet", "시장 구조", "시장 폭 악화", "상위 200종목 중 60일선 위 종목 비율의 20거래일 감소폭(5년 백분위). 지수 20일 수익률이 플러스일 때만 반영.", 5, bdet, s_bdet, "pp"),
        ("turn", "투자 심리", "거래 회전율", "거래대금 20일 평균 ÷ 코스피 시가총액(5년 백분위).", 10, turn20, pct_series(turn20), "pct2"),
        ("ind", "투자 심리", "개인 추격매수", "상승장(60일 수익률 플러스) 개인 순매수 20일 누적 ÷ 시가총액(5년 백분위). 하락장 물타기는 0점.", 5, ind20, s_ind, "ind"),
    ]
    stage("scores")
    TOTW = sum(c[4] for c in comps)
    comp_score = [None] * n
    for i in range(n):
        num = den = 0.0
        for c in comps:
            sc = c[6][i]
            if sc is not None:
                num += sc * c[4]; den += c[4]
        if den >= 60:
            comp_score[i] = round(num / den, 1)

    last = max(i for i in range(n) if comp_score[i] is not None)

    def back(arr, k):
        j = last - k
        return arr[j] if j >= 0 else None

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
        if kind == "ind":
            return "{:+,.0f}억원".format(v * capK[i] / 1e8)
        return str(v)

    out_comps = []
    for key, area, nm, desc, w, raw, sc, kind in comps:
        cur = sc[last]
        o = {"key": key, "area": area, "name": nm, "desc": desc, "weight": w, "value": fmt(kind, raw[last], last),
             "score": None if cur is None else round(cur), "points": None if cur is None else round(cur * w / 100, 1),
             "d1": back(sc, 1), "w1": back(sc, 5), "m1": back(sc, 21),
             "spark": [None if v is None else round(v) for v in sc[max(0, last - 249):last + 1]]}
        for k in ("d1", "w1", "m1"):
            o[k] = None if o[k] is None else round(o[k])
        out_comps.append(o)
    cs = comp_score[last]
    peak20 = max(v for v in comp_score[max(0, last - 20):last + 1] if v is not None)
    max20 = max(v for v in comp_score[max(0, last - 20):last + 1] if v is not None)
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
    hist = [{"d": days[i], "s": comp_score[i], "k": close[i]} for i in range(max(0, last - 1249), last + 1) if comp_score[i] is not None]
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
        "d1": back(comp_score, 1), "w1": back(comp_score, 5), "m1": back(comp_score, 21),
        "kospi": close[last],
        "components": out_comps,
        "history": hist,
        "events": events[-8:],
        "credit_last": None if not credit_last else {"date": credit_last[0].isoformat(), "value": credit_last[1]},
        "per_last": per_last, "pbr_last": pbr_last, "total_weight": TOTW,
        "caps": {"kospi": cap_ks, "kosdaq": cap_kq},
        "notes": "13개 지표·100점 배점(가격 25, 투기 25, 가치 20, 시장 구조 15, 투자 심리 15). 각 지표를 0~100점으로 매긴 뒤 배점만큼 반영한다. 백분위는 최근 5년(1,250거래일) 기준이고, PER·PBR·신용 비율은 과거 일별 자료가 없어 장기 평균·범위 기준 정규분포 근사, 신용 증가율·기업이익 괴리는 구간 점수다. 시가총액은 오늘 네이버 전 종목 합산 값을 지수 비율로 과거에 되돌려 쓰고(상장·증자 효과 제외), 시장 폭은 현재 시가총액 상위 200종목 기준(생존 편향). 신용융자·PER·PBR 보도 값은 사이 날짜를 보간한다.",
        "diag": diag,
    }
    for k in ("d1", "w1", "m1"):
        data[k] = None if data[k] is None else round(data[k])
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    import os
    if os.path.exists("kospi_heat_err.json"):
        os.remove("kospi_heat_err.json")
    print(data["asof"], data["score"], data["state"], [(c["key"], c["score"]) for c in out_comps], diag)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        json.dump({"error": traceback.format_exc()[-3000:], "diag": diag, "at": datetime.now(KST).isoformat()},
                  open("kospi_heat_err.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        raise
