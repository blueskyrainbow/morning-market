"""한국 수급 최근 5거래일 합산 → flows.json

- 투자자별 순매수(코스피·코스닥, 억원): 네이버 증권 모바일 API index/{시장}/trend?bizdate= 의 일별 값(개인·외국인·기관) 합산
- 외국인·기관 순매수/순매도 상위 10(코스피): 시가총액 상위 300종목의 일별 순매매 수량 × 그날 종가로 금액을 추정해 5거래일 합산
"""
import json, sys, time, urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept": "application/json", "Referer": "https://m.stock.naver.com/"}
API = "https://m.stock.naver.com/api"


def get(path, tries=3):
    err = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(API + path, headers=UA), timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            err = e
            time.sleep(1 + i * 2)
    raise err


def num(s):
    if s is None:
        return 0.0
    s = str(s).replace(",", "").replace("+", "").strip()
    try:
        return float(s)
    except ValueError:
        return 0.0


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "flows.json"
    price = get("/index/KOSPI/price?pageSize=10&page=1")
    days = sorted({p["localTradedAt"] for p in price})[-5:]
    win = [d.replace("-", "") for d in days]
    print("window", days, flush=True)

    market = {}
    for mk in ("KOSPI", "KOSDAQ"):
        rows = []
        for d in win:
            try:
                t = get("/index/%s/trend?bizdate=%s" % (mk, d))
            except Exception as e:
                print("trend fail", mk, d, e, flush=True)
                continue
            if t.get("bizdate") != d:
                continue
            rows.append({"d": "%s-%s-%s" % (d[:4], d[4:6], d[6:]), "personal": num(t.get("personalValue")),
                         "foreign": num(t.get("foreignValue")), "inst": num(t.get("institutionalValue"))})
        s = {k: round(sum(r[k] for r in rows)) for k in ("personal", "foreign", "inst")}
        market[mk] = {"days": rows, "sum": s, "n": len(rows)}
        print(mk, len(rows), s, flush=True)

    stocks = []
    for page in (1, 2, 3):
        try:
            res = get("/stocks/marketValue/KOSPI?page=%d&pageSize=100" % page)
        except Exception as e:
            print("list fail", page, e, flush=True)
            continue
        for st in res.get("stocks", []):
            if st.get("stockEndType") == "stock":
                stocks.append((st["itemCode"], st["stockName"]))
    print("universe", len(stocks), flush=True)

    agg = []
    seen_days = set()
    fails = 0
    for code, name in stocks:
        try:
            tr = get("/stock/%s/trend?pageSize=10" % code)
        except Exception:
            fails += 1
            continue
        f = o = 0.0
        for e in tr:
            if e.get("bizdate") in win:
                seen_days.add(e["bizdate"])
                c = num(e.get("closePrice"))
                f += num(e.get("foreignerPureBuyQuant")) * c
                o += num(e.get("organPureBuyQuant")) * c
        agg.append((name, code, f / 1e8, o / 1e8))
        time.sleep(0.05)
    print("stocks ok", len(agg), "fail", fails, "days seen", sorted(seen_days), flush=True)
    if len(agg) < 100:
        raise SystemExit("종목 데이터가 부족해 저장하지 않음")

    def top(idx, sign):
        xs = [a for a in agg if (a[idx] > 0 if sign > 0 else a[idx] < 0)]
        xs.sort(key=lambda a: -a[idx] * sign)
        return [[a[0], round(abs(a[idx]), 1), a[1]] for a in xs[:10]]

    out = {
        "updated": datetime.now(KST).strftime("%Y-%m-%dT%H:%M+09:00"),
        "window": days,
        "label": "%s~%s" % (days[0][5:].replace("-", "/"), days[-1][5:].replace("-", "/")),
        "market": market,
        "foreign": {"buy": top(2, 1), "sell": top(2, -1)},
        "inst": {"buy": top(3, 1), "sell": top(3, -1)},
        "universe": len(agg),
        "src": "네이버 증권(한국거래소 집계) 일별 투자자별 매매. 종목 금액은 일별 순매매 수량×종가로 추정한 5거래일 합산(코스피 시가총액 상위 %d종목)" % len(agg),
    }
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("saved", out["label"], out["foreign"]["buy"][:3], flush=True)


if __name__ == "__main__":
    main()
