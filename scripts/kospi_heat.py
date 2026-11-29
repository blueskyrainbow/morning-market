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


def get(url, headers=None, tries=3):
    h = {"User-Agent": UA}; h.update(headers or {})
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=40) as f:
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


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "kospi_heat.json"
    K = kospi_daily()
    days = sorted(K)[-NDAYS:]
    n = len(days)
    close = [K[d]["close"] for d in days]
    value = [K[d]["value"] for d in days]
    ind = [K[d]["ind"] for d in days]
    diag["kospi"] = [days[0], days[-1], n]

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
    med20 = [None] * n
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
        for i in range(20, n):
            d0, d1 = days[i - 20], days[i]
            rs = sorted(s[d1] / s[d0] - 1 for s in series if d0 in s and d1 in s and s[d0] > 0)
            if len(rs) >= 50:
                m = len(rs) // 2
                med20[i] = rs[m] if len(rs) % 2 else (rs[m - 1] + rs[m]) / 2
    except Exception as e:
        diag["breadth"] = repr(e)[:200]

    credit, credit_last = credit_series(days)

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
    # 시가총액은 지수에 비례한다고 보고(상장·증자 효과 무시) 지수로 나눠 규모 변화를 지움
    turn20 = [sum(value[i - 19:i + 1]) / 20 / close[i] if i >= 19 else None for i in range(n)]
    ind20 = [None] * n
    for i in range(19, n):
        w = ind[i - 19:i + 1]
        if all(x is not None for x in w):
            ind20[i] = sum(w) / close[i]
    levsh = [None] * n
    if etf_ok:
        for i in range(4, n):
            a, b = sum(lev[i - 4:i + 1]), sum(inv[i - 4:i + 1])
            levsh[i] = a / (a + b) if a + b > 0 else None
    gapb = [r20[i] - med20[i] if (r20[i] is not None and med20[i] is not None) else None for i in range(n)]
    # 신용융자 약 3개월(60거래일) 증가율 → 점수: 0% = 50, +20% 이상 = 100, -20% 이하 = 0
    cr60 = [credit[i] / credit[i - 60] - 1 if i >= 60 and credit[i] and credit[i - 60] else None for i in range(n)]
    cr_score = [None if v is None else round(max(0, min(100, 50 + v * 250)), 1) for v in cr60]

    p_gap200, p_r60, p_vol = pct_series(gap200), pct_series(r60), pct_series(vol20)
    s_vol = [None if p_vol[i] is None or r60[i] is None else (p_vol[i] if r60[i] >= 0.10 else 0.0) for i in range(n)]
    p_ind = pct_series(ind20)
    s_ind = [None if p_ind[i] is None or r60[i] is None else (p_ind[i] if r60[i] > 0 else 0.0) for i in range(n)]

    comps = [
        ("gap200", "장기 추세 이격", "KOSPI가 200일 이동평균에서 위로 벗어난 정도(5년 백분위).", 0.5, gap200, p_gap200, "pct"),
        ("r60", "상승 속도", "KOSPI 60일 수익률(5년 백분위). 석 달 안에 얼마나 빨리 올랐는지.", 0.5, r60, p_r60, "pct"),
        ("vol", "상승장 변동성", "60일 수익률 +10% 이상일 때만 20일 변동성 백분위, 아니면 0. 오르면서 흔들림이 커지면 막판 과열.", 1, vol20, s_vol, "pct1"),
        ("credit", "신용융자 증가율", "신용거래융자 잔고(코스피+코스닥) 약 3개월 증가율. 0% = 50점, +20% 이상 = 100점, -20% 이하 = 0점.", 1, cr60, cr_score, "pct"),
        ("lev", "레버리지 선호", "레버리지 ETF 거래대금 ÷ (레버리지+인버스) 5일 합(KODEX·TIGER 레버리지, KODEX 인버스·200선물인버스2X, 5년 백분위).", 1, levsh, pct_series(levsh), "pct1"),
        ("ind", "개인 순매수", "KOSPI 개인 순매수 20일 누적(시총 대비, 5년 백분위). 60일 수익률이 플러스일 때만 반영, 하락장 물타기는 0.", 1, ind20, s_ind, "ind"),
        ("breadth", "지수-종목 괴리", "KOSPI 20일 수익률 − 시가총액 상위 200종목 20일 수익률 중앙값(5년 백분위). 소수 대형주만 오르는 좁은 상승일수록 과열.", 1, gapb, pct_series(gapb), "pp"),
        ("turn", "회전율", "거래대금 20일 평균 ÷ 시가총액(지수로 대신, 5년 백분위). 시장 규모가 커진 효과를 뺀 거래 열기.", 1, turn20, pct_series(turn20), "turn"),
    ]
    comp_score = [None] * n
    for i in range(n):
        num = den = 0.0
        for c in comps:
            s = c[5][i]
            if s is not None:
                num += s * c[3]; den += c[3]
        if den >= 4:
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
        if kind == "pp":
            return "%+.2f%%p" % (v * 100)
        if kind == "ind":
            return "{:+,.0f}억원".format(v * close[i] / 1e8)
        if kind == "turn":
            return "%.1f조원" % (v * close[i] / 1e12)
        return str(v)

    out_comps = []
    for key, nm, desc, w, raw, sc, kind in comps:
        cur = sc[last]
        o = {"key": key, "name": nm, "desc": desc, "weight": w, "value": fmt(kind, raw[last], last),
             "score": None if cur is None else round(cur), "d1": back(sc, 1), "w1": back(sc, 5), "m1": back(sc, 21),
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
        "notes": "점수는 각 지표의 최근 5년(1,250거래일) 백분위(신용융자는 증가율 구간 점수). 종합 점수는 가중 평균(①② 0.5, 나머지 1). 시장 폭은 현재 시가총액 상위 200종목 기준(생존 편향 있음), 회전율·개인 순매수는 시가총액을 지수 수준으로 대신했다. 신용융자는 보도 값을 보간해 쓴다.",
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
