"""Cboe 공식 일별 종가 파일에서 VIX·VIX3M을 받아 vix.json으로 저장(VIX/VIX3M 기간구조 비율)."""
import csv, io, json, sys, urllib.request
from datetime import datetime, timezone, timedelta

KST = timezone(timedelta(hours=9))
BASE = "https://cdn.cboe.com/api/global/us_indices/daily_prices/%s_History.csv"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}


def closes(sym):
    req = urllib.request.Request(BASE % sym, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:  # cdn-api.cboe.com 으로 리다이렉트됨
        text = r.read().decode("utf-8", "replace")
    out = {}
    for row in csv.reader(io.StringIO(text)):
        if len(row) < 5 or not row[0][:1].isdigit():
            continue
        m, d, y = row[0].split("/")
        out["%s-%s-%s" % (y, m, d)] = float(row[4])
    return out


def yahoo(sym):
    """Cboe 파일이 하루 이상 늦게 올라올 때 쓰는 보조 원천(야후 일봉 종가). 장중인 오늘 봉은 뺀다."""
    url = "https://query1.finance.yahoo.com/v8/finance/chart/%s?range=1mo&interval=1d" % urllib.request.quote(sym)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        res = json.loads(r.read().decode("utf-8"))["chart"]["result"][0]
    ny = timezone(timedelta(hours=-5))
    now = datetime.now(ny)
    out = {}
    for ts, c in zip(res["timestamp"], res["indicators"]["quote"][0]["close"]):
        if c is None:
            continue
        d = datetime.fromtimestamp(ts, ny).date()
        if d == now.date() and (now.hour, now.minute) < (16, 30):
            continue
        out[d.isoformat()] = float(c)
    return out


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "vix.json"
    v, v3 = closes("VIX"), closes("VIX3M")
    src = "Cboe daily prices (VIX_History.csv, VIX3M_History.csv)"
    try:
        yv, y3 = yahoo("^VIX"), yahoo("^VIX3M")
        last_c = max(set(v) & set(v3))
        add = sorted(d for d in set(yv) & set(y3) if d > last_c)
        for d in add:
            v[d], v3[d] = yv[d], y3[d]
        if add:
            src += " + Yahoo ^VIX·^VIX3M (%s, Cboe 파일 게시 전)" % ", ".join(add)
    except Exception as e:
        print("Yahoo 보조 실패:", e)
    # 사용자가 알려 준 VIX 종가(us_manual.json): VIX 추이에만 덧씌움(VIX3M이 없으면 기간구조는 그 이전 날짜 기준 유지)
    try:
        for d, x in json.load(open("us_manual.json", encoding="utf-8")).get("vix", {}).items():
            v[d] = float(x)
    except Exception:
        pass
    days = sorted(set(v) & set(v3))[-15:]
    hist = [{"date": d, "vix": round(v[d], 2), "vix3m": round(v3[d], 2), "ratio": round(v[d] / v3[d], 4)} for d in days]
    last = hist[-1]
    streak = 0
    for h in reversed(hist):
        if (h["ratio"] >= 1) == (last["ratio"] >= 1):
            streak += 1
        else:
            break
    data = {
        "source": src,
        "date": last["date"], "label": last["date"][5:].replace("-", "/"),
        "vix": last["vix"], "vix3m": last["vix3m"], "ratio": last["ratio"],
        "state": "백워데이션" if last["ratio"] >= 1 else "콘탱고", "streak_days": streak,
        "recent": hist,
        "vix_history": [{"date": d, "value": round(v[d], 2)} for d in sorted(v)[-260:]],
        "fetched": datetime.now(KST).strftime("%Y-%m-%dT%H:%M+09:00"),
    }
    try:
        old = json.load(open(path, encoding="utf-8"))
        if old.get("recent") == hist and old.get("vix_history") == data["vix_history"] and old.get("source") == src:
            print("변화 없음", last); return
    except Exception:
        pass
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("저장:", last, data["state"], streak)


if __name__ == "__main__":
    main()
