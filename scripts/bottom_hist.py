"""미국 바닥 신호 그래프용 일별 데이터를 tape_hist.json 의 "bottom" 키에 저장(tape_hist.py 다음 단계로 실행).

breadth ② NYSE 상승 종목 비율(상승/(상승+하락))과 10일 지수이동평균 — McClellan Financial Publications 무료 공개 파일
sp      ④ S&P 500 종가·50일선·200일선·(종가-50일선)/50일 표준편차 — Yahoo ^GSPC
hy      ⑤ 하이일드 스프레드 일별·30일선·60일선 — hy_cache.json(FRED) + hy_manual.json(사용자 확인 값 우선)
term    ⑥ VIX/VIX3M — Cboe 일별 종가(늦으면 Yahoo 보완)
한 항목이 실패하면 그 항목만 이전 값을 유지한다(stale).
"""
import json, os, sys, urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vix as vx  # noqa: E402

KST = timezone(timedelta(hours=9))
N = 252
OSC = "https://www.mcoscillator.com/data/osc_data/OSC-DATA.xls"


def rnd(a, n):
    return [None if v is None else round(v, n) for v in a]


def sma(v, w):
    return [None if i < w - 1 else sum(v[i - w + 1:i + 1]) / w for i in range(len(v))]


def cut(d, **s):
    return {"d": d[-N:], **{k: v[-N:] for k, v in s.items()}}


def breadth(old):
    import xlrd
    b = urllib.request.urlopen(urllib.request.Request(OSC, headers=vx.UA), timeout=40).read()
    w = xlrd.open_workbook(file_contents=b)
    s = w.sheet_by_index(0)
    pct = dict(zip(old.get("d", []), old.get("pct", [])))   # 파일에서 빠진 옛 날짜는 이전 수집분 유지
    n = 0
    for i in range(s.nrows):
        c = s.row(i)
        if c[0].ctype == 3 and c[1].ctype == 2 and c[2].ctype == 2 and c[1].value + c[2].value > 500:
            pct[str(xlrd.xldate_as_datetime(c[0].value, w.datemode))[:10]] = round(100 * c[1].value / (c[1].value + c[2].value), 2)
            n += 1
    if n < 60:
        raise RuntimeError("OSC-DATA short %d" % n)
    d = sorted(pct)
    v = [pct[x] for x in d]
    e = [None] * 9 + [sum(v[:10]) / 10]
    for x in v[10:]:
        e.append(e[-1] + (x - e[-1]) * 2 / 11)
    ev = []   # 40 아래에서 10거래일 안에 61.5 위로 올라선 날
    for i in range(10, len(d)):
        if e[i] > 61.5 and e[i - 1] <= 61.5 and any(q is not None and q < 40 for q in e[max(0, i - 10):i]):
            ev.append(d[i])
    return {**cut(d, pct=v, ema=rnd(e, 2)), "ev": ev}


def sp():
    url = "https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC?range=3y&interval=1d"
    r = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=vx.UA), timeout=30).read())["chart"]["result"][0]
    ny = timezone(timedelta(hours=-5))
    now = datetime.now(ny)
    m = {}
    for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]):
        day = datetime.fromtimestamp(t, ny).date()
        if c is None or (day == now.date() and (now.hour, now.minute) < (16, 30)):
            continue
        m[day.isoformat()] = float(c)
    d = sorted(m)
    v = [m[x] for x in d]
    if len(v) < 400:
        raise RuntimeError("GSPC short")
    a, b = sma(v, 50), sma(v, 200)
    z, sd = [], []
    for i in range(len(v)):
        if a[i] is None:
            z.append(None); sd.append(None); continue
        q = (sum((x - a[i]) ** 2 for x in v[i - 49:i + 1]) / 49) ** .5
        sd.append(q); z.append((v[i] - a[i]) / q)
    below = 0
    while b[-1 - below] is not None and v[-1 - below] < b[-1 - below]:
        below += 1
    return {**cut(d, c=rnd(v, 2), z=rnd(z, 2)), "b200": below, "ma50": round(a[-1], 1), "ma200": round(b[-1], 1), "sd": round(sd[-1], 1)}


def hy():
    m = json.load(open("hy_cache.json", encoding="utf-8"))
    m.update({k: float(v) for k, v in json.load(open("hy_manual.json", encoding="utf-8"))["values"].items()})
    d = sorted(m)
    v = [m[x] for x in d]
    return cut(d, v=v, m30=rnd(sma(v, 30), 3), m60=rnd(sma(v, 60), 3))


def term():
    a, b = vx.closes("VIX"), vx.closes("VIX3M")
    try:
        ya, yb = vx.yahoo("^VIX"), vx.yahoo("^VIX3M")
        last = max(set(a) & set(b))
        for x in set(ya) & set(yb):
            if x > last:
                a[x], b[x] = ya[x], yb[x]
    except Exception as e:  # noqa
        print("Yahoo 보조 실패", e)
    d = sorted(set(a) & set(b))
    return cut(d, r=[round(a[x] / b[x], 4) for x in d])


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "tape_hist.json"
    J = json.load(open(path, encoding="utf-8"))
    try:   # 바로 앞 단계(tape_hist.py)가 파일을 새로 쓰므로 이전 값은 커밋된 파일에서 읽는다
        import subprocess
        old = json.loads(subprocess.check_output(["git", "show", "HEAD:" + path])).get("bottom", {})
    except Exception:
        old = {}
    out = {"updated": datetime.now(KST).strftime("%Y-%m-%dT%H:%M+09:00")}
    for k, f in (("breadth", lambda: breadth(old.get("breadth", {}))), ("sp", sp), ("hy", hy), ("term", term)):
        try:
            out[k] = f()
            print(k, len(out[k]["d"]), out[k]["d"][0], out[k]["d"][-1], {q: (w[-1] if isinstance(w, list) and w else w) for q, w in out[k].items()})
        except Exception as e:  # noqa
            print("FAIL", k, repr(e)[:200])
            if k in old:
                out[k] = {**old[k], "stale": True}
    J["bottom"] = out
    json.dump(J, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
