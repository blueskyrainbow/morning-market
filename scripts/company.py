"""산업동향·기업분석·기업뉴스 수집: 종목 종가(야후 차트), 주가 관련 기업뉴스, 산업·기술 변화 뉴스(구글 뉴스 RSS, 한국어 + 해외 영문 gnews)를 company.json 으로.
종목 목록은 companies.json 의 list([{tk, name, q}]), 산업 테마는 industry([{id, name, q}])."""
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
def news(q, n=12, skip=(), want=None, drop=None, n_raw=60, en=False):
    loc = {"hl": "en-US", "gl": "US", "ceid": "US:en"} if en else {"hl": "ko", "gl": "KR", "ceid": "KR:ko"}
    u = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q + " when:7d", **loc})
    root = ET.fromstring(get(u))
    out, seen = [], set()
    for it in root.iter("item"):
        t = html.unescape(it.findtext("title") or "").strip()
        src = (it.find("source").text if it.find("source") is not None else "") or ""
        if src and t.endswith(" - " + src): t = t[: -len(src) - 3]
        key = re.sub(r"\W", "", t)[:40]
        if not t or key in seen or src in skip or re.search(r"(?i)free download|download e|설치 무료", t): continue
        if want and not re.search(want, t): continue
        if drop and re.search(drop, t): continue
        seen.add(key)
        try: dt = email.utils.parsedate_to_datetime(it.findtext("pubDate")).astimezone(KST)
        except Exception: dt = None
        out.append({"t": t, "src": src, "url": it.findtext("link"), "d": dt.strftime("%Y-%m-%d %H:%M") if dt else ""})
    out.sort(key=lambda x: x["d"], reverse=True)
    return out[:n]
# 주가와 관련된 기업뉴스만: 실적·가이던스, 목표주가·투자의견, 급등락·신고가, 수주·계약, M&A·지분, 규제·소송, 자사주·배당 등
STOCK = (r"(?i)주가|주식|목표가|목표주가|투자의견|매수|매도|급등|급락|폭등|폭락|강세|약세|상승|하락|반등|신고가|신저가|시총|시가총액|"
         r"실적|매출|영업이익|순이익|이익|어닝|EPS|가이던스|전망치|컨센서스|분기|월가|증권가|애널리스트|상향|하향|"
         r"수주|계약|공급|인수|합병|M&A|지분|투자 유치|자사주|배당|분할|상장|IPO|공매도|규제|제재|소송|반독점|수출 통제|관세|청문회|"
         r"\d+(\.\d+)?%|\$\d|달러")
CAT = [("실적", r"(?i)실적|매출|영업이익|순이익|어닝|EPS|가이던스|분기"), ("목표가", r"목표가|목표주가|투자의견|상향|하향|월가|증권가|애널리스트"),
       ("급등락", r"급등|급락|폭등|폭락|신고가|신저가|강세|약세|\d+(\.\d+)?%"), ("M&A·지분", r"(?i)인수|합병|M&A|지분|투자 유치|상장|IPO"),
       ("수주·계약", r"수주|계약|공급|파트너십|협력"), ("규제·소송", r"규제|제재|소송|반독점|수출 통제|관세|청문회"), ("주주환원", r"자사주|배당|분할")]
def tag(t):
    for k, rx in CAT:
        if re.search(rx, t): return k
    return "주가"
def stock_news(c):
    """종목 뉴스: '주가'·'실적'을 붙인 검색과 기본 검색을 합쳐 주가 관련 제목만 남김."""
    skip = tuple(c.get("skip_src", [])); got, seen = [], set()
    first = c["q"].split(" OR ")
    # 제목에 그 기업 이름이 있어야 함(다른 기업 기사 섞임 방지)
    names = {w.strip('"').split(" ")[0] for w in first} | {re.sub(r"\(.*?\)", "", c["name"]), c["tk"]} | set(re.findall(r"\((.*?)\)", c["name"]))
    must = "(?i)" + "|".join(re.escape(n) for n in names if len(n) >= 3)
    qs = [" OR ".join(f"{w} 주가" for w in first[:2]), " OR ".join(f"{w} 실적" for w in first[:2]), c["q"]]
    for q in qs:
        try: rs = news(q, n=40, skip=skip, want=STOCK)
        except Exception as e:
            print("news fail", c["tk"], q, e, flush=True); continue
        for r in rs:
            if not re.search(must, r["t"]): continue
            k = re.sub(r"\W", "", r["t"])[:40]
            if k in seen: continue
            seen.add(k); r["tag"] = tag(r["t"]); got.append(r)
        time.sleep(0.5)
    got.sort(key=lambda x: x["d"], reverse=True)
    return got[:12]
# 산업 뉴스는 개별 주가 기사(특징주 등)를 빼고 기술·수요·투자·정책 변화 위주로
IND_DROP = r"특징주|주가|급등|급락|목표가|목표주가|\[마감\]|마감시황|코스피|코스닥|증시"
# 해외(영문) 뉴스: 구글 뉴스 영어판. 제목은 영어 원문 그대로 보여 줌
EN_STOCK = (r"(?i)stock|shares|price target|upgrade|downgrade|earnings|revenue|guidance|profit|forecast|analyst|deal|acquir|merger|stake|"
            r"lawsuit|antitrust|probe|export|tariff|ban|surge|plunge|soar|slump|rally|record|IPO|buyback|dividend|\d+(\.\d+)?%|\$\d")
EN_NAME = {"AAPL": "Apple|iPhone", "GOOGL": "Google|Alphabet|Gemini|Waymo", "MSFT": "Microsoft|Azure|Copilot", "NVDA": "Nvidia",
           "AMZN": "Amazon|AWS", "SPCX": "SpaceX|Starlink", "TSM": "TSMC|Taiwan Semiconductor", "META": "Meta|Zuckerberg",
           "ANT": "Anthropic|Claude", "AVGO": "Broadcom", "TSLA": "Tesla|Musk", "SKHY": "SK Hynix|Hynix", "MU": "Micron",
           "AMD": "AMD|Lisa Su", "PLTR": "Palantir", "PANW": "Palo Alto", "CRWD": "CrowdStrike"}
EN_Q = {"SKHY": "SK Hynix", "SPCX": "SpaceX OR Starlink", "TSM": "TSMC", "ANT": "Anthropic", "GOOGL": "Alphabet OR Google",
        "META": "Meta Platforms", "AMD": "AMD", "PANW": "Palo Alto Networks"}
def ko(text):
    """영어 제목 한국어 번역(구글 번역 공개 엔드포인트). 실패하면 None."""
    for _ in range(2):
        try:
            u = "https://translate.googleapis.com/translate_a/single?" + urllib.parse.urlencode({"client": "gtx", "sl": "en", "tl": "ko", "dt": "t", "q": text})
            j = json.loads(get(u, 20))
            r = "".join(x[0] for x in j[0] if x and x[0]).strip()
            if r: return r
        except Exception as e:
            print("translate fail", str(e)[:60], flush=True); time.sleep(1)
    return None
def translate(new, old):
    """새 해외 기사에 tk(한국어 제목)를 붙임. 이미 번역한 같은 URL·제목은 재사용."""
    cache = {}
    for n in old or []:
        if n.get("tk"): cache[n.get("url")] = n["tk"]; cache[n.get("t")] = n["tk"]
    for n in new or []:
        k = cache.get(n.get("url")) or cache.get(n.get("t")) or ko(n["t"])
        if k: n["tk"] = k
    return new
def global_stock(c):
    tk = c["tk"]; q = EN_Q.get(tk) or {"AAPL": "Apple", "MSFT": "Microsoft", "NVDA": "Nvidia", "AMZN": "Amazon", "AVGO": "Broadcom", "TSLA": "Tesla", "MU": "Micron", "PLTR": "Palantir", "CRWD": "CrowdStrike"}.get(tk, c["tk"])
    must = "(?i)" + EN_NAME.get(tk, re.escape(tk))
    try: rs = news(q + " stock", n=40, want=EN_STOCK, en=True)
    except Exception as e:
        print("gnews fail", tk, e, flush=True); return None
    out = [r for r in rs if re.search(must, r["t"])]
    for r in out: r["tag"] = ""
    return out[:6]
EN_DROP = r"(?i)stock|shares|price target|nasdaq|dow jones|s&p 500|top picks|to buy|etf|premarket|how to|download"
def global_industry(c):
    if not c.get("qe"): return None
    try: return news(c["qe"], n=6, drop=EN_DROP, en=True)
    except Exception as e:
        print("gind fail", c["id"], e, flush=True); return None
def industry(cfg, old):
    out = []
    for c in cfg:
        o = next((x for x in old if x.get("id") == c["id"]), {})
        try: nw = news(c["q"], n=10, drop=IND_DROP) or o.get("news", [])
        except Exception as e:
            print("industry fail", c["id"], e, flush=True); nw = o.get("news", [])
        g = global_industry(c); time.sleep(1)
        g = translate(g, o.get("gnews")) if g is not None else o.get("gnews", [])
        out.append({"id": c["id"], "name": c["name"], "desc": c.get("desc", ""), "news": nw, "gnews": g})
        print("ind", c["id"], len(nw), flush=True); time.sleep(1)
    return out
def main(path):
    full = json.load(open("companies.json", encoding="utf-8")); cfg = full["list"]
    try: old = json.load(open(path, encoding="utf-8"))
    except Exception: old = {"items": {}}
    items = {}
    for c in cfg:
        tk = c["tk"]; o = old.get("items", {}).get(tk, {})
        p = price(tk) or o.get("price")
        nw = stock_news(c) or o.get("news", [])
        g = global_stock(c)
        g = translate(g, o.get("gnews")) if g is not None else o.get("gnews", [])
        items[tk] = {"name": c["name"], "price": p, "news": nw, "gnews": g}
        print(tk, p, len(nw), flush=True); time.sleep(1)
    ind = industry(full.get("industry", []), old.get("industry", []))
    json.dump({"updated": datetime.now(KST).strftime("%Y-%m-%dT%H:%M:%S+09:00"), "items": items, "industry": ind},
              open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "company.json")
