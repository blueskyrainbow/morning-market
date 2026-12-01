"""기업분석·기업뉴스 수집: 종목 종가(야후 차트)와 최근 뉴스(구글 뉴스 RSS, 한국어)를 company.json 으로.
종목 목록은 저장소 루트 companies.json 의 list([{tk, name, q}])."""
import json, sys, time, urllib.request, urllib.parse, email.utils, html, re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
KST = timezone(timedelta(hours=9))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
def get(u, t=30):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read()
def price(tk):
    for host in ("query1", "query2"):
        try:
            j = json.loads(get(f"https://{host}.finance.yahoo.com/v8/finance/chart/{tk}?range=10d&interval=1d"))
            r = j["chart"]["result"][0]; ts = r["timestamp"]; c = r["indicators"]["quote"][0]["close"]
            pts = [(datetime.fromtimestamp(t, timezone(timedelta(hours=-5))).strftime("%Y-%m-%d"), v) for t, v in zip(ts, c) if v]
            # 미국 장중이면 오늘 미완성 봉은 버림
            meta = r.get("meta", {}); now = time.time()
            reg = meta.get("currentTradingPeriod", {}).get("regular", {})
            if reg and reg.get("start", 0) <= now <= reg.get("end", 0) and len(pts) > 1:
                pts = pts[:-1]
            d, v = pts[-1]; pd, pv = pts[-2]
            return {"date": d, "close": round(v, 2), "prev": round(pv, 2), "chg": round((v / pv - 1) * 100, 2)}
        except Exception as e:
            print("price fail", tk, host, e, flush=True)
    return None
def news(q, n=12, skip=()):
    u = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q + " when:7d", "hl": "ko", "gl": "KR", "ceid": "KR:ko"})
    root = ET.fromstring(get(u))
    out, seen = [], set()
    for it in root.iter("item"):
        t = html.unescape(it.findtext("title") or "").strip()
        src = (it.find("source").text if it.find("source") is not None else "") or ""
        if src and t.endswith(" - " + src): t = t[: -len(src) - 3]
        key = re.sub(r"\W", "", t)[:40]
        if not t or key in seen or src in skip or re.search(r"(?i)free download|download e|설치 무료", t): continue
        seen.add(key)
        try: dt = email.utils.parsedate_to_datetime(it.findtext("pubDate")).astimezone(KST)
        except Exception: dt = None
        out.append({"t": t, "src": src, "url": it.findtext("link"), "d": dt.strftime("%Y-%m-%d %H:%M") if dt else ""})
    out.sort(key=lambda x: x["d"], reverse=True)
    return out[:n]
def main(path):
    cfg = json.load(open("companies.json", encoding="utf-8"))["list"]
    try: old = json.load(open(path, encoding="utf-8"))
    except Exception: old = {"items": {}}
    items = {}
    for c in cfg:
        tk = c["tk"]; o = old.get("items", {}).get(tk, {})
        p = price(tk) or o.get("price")
        try: nw = news(c["q"], skip=tuple(c.get("skip_src", []))) or o.get("news", [])
        except Exception as e:
            print("news fail", tk, e, flush=True); nw = o.get("news", [])
        items[tk] = {"name": c["name"], "price": p, "news": nw}
        print(tk, p, len(nw), flush=True); time.sleep(1)
    json.dump({"updated": datetime.now(KST).strftime("%Y-%m-%dT%H:%M:%S+09:00"), "items": items},
              open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "company.json")
