"""미국 주요 운용사 액티브 ETF 최근 10거래일 신규·증가·복수 동시 매수·감소·완전 편출 → etf_flows.json

- ARK 6개: arkfunds.io 가 모아 둔 ARK 일일 매매 공시(trades)와 보유 내역 가격
- 캐피털그룹 5개: 매일 공개하는 보유 내역 파일을 etf_snap/ 에 쌓아 두고, 기간 첫날 직전 보유와 최신 보유를 비교
  (설정·환매로 전 종목이 같은 비율로 늘거나 준 몫은 중앙값 비율로 빼서 실제 매매만 남김)
- 블랙록(iShares) 3개: 보유 내역 파일을 받을 수 있으면 같은 방식, 막히면 건너뜀
2개 이상 운용사가 같은 방향으로 거래한 종목을 공통 매수/매도, 양쪽이 섞이면 엇갈림으로 표시.
"""
import csv, io, json, os, re, statistics, sys, time, urllib.request
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xlsx_mini  # noqa: E402

KST = timezone(timedelta(hours=9))
NY = timezone(timedelta(hours=-5))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "*/*"}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAP = os.path.join(ROOT, "etf_snap")

ARK = ["ARKK", "ARKW", "ARKQ", "ARKG", "ARKF", "ARKX"]
CG = ["CGGR", "CGDV", "CGUS", "CGGO", "CGDG"]
JPM = {"JGRO": "46654Q609", "JAVA": "46641Q167", "JEPI": "46641Q332", "JEPQ": "46654Q203", "JPEF": "46654Q781"}
ISH = {"BAI": (339081, "ishares-a-i-innovation-and-tech-active-etf"),
       "DYNF": (307283, "ishares-u-s-equity-factor-rotation-active-etf"),
       "BLCV": (331795, "ishares-large-cap-value-active-etf")}
AVANTIS = {"AVUS": "avantis-us-equity-etf", "AVLV": "avantis-us-large-cap-value-etf", "AVUV": "avantis-us-small-cap-value-etf"}
GRNY_URL = "https://grannyshots.com/fundstrat-granny-shots-us-large-cap-etf/grny-holdings/"
NDAYS = 10
MGR = {**{t: "ARK" for t in ARK}, "GRNY": "펀드스트랫", **{t: "아반티스" for t in AVANTIS}, **{t: "캐피털그룹" for t in CG}, **{t: "블랙록" for t in ISH}, **{t: "JP모건" for t in JPM},
       **{t: "피델리티" for t in ("FBCG", "FMAG", "FGRO")}, **{t: "T로우" for t in ("TCHP", "TCAF", "TGRW", "TSPA", "TEQI", "TDVG")}, **{t: "알저" for t in ("ATFV", "CNEQ")}}
KO = {"NVDA": "엔비디아", "MSFT": "마이크로소프트", "AAPL": "애플", "AMZN": "아마존", "GOOGL": "알파벳A", "GOOG": "알파벳C",
      "META": "메타", "TSLA": "테슬라", "AVGO": "브로드컴", "AMD": "AMD", "TSM": "TSMC", "NFLX": "넷플릭스", "ANT": "앤트로픽",
      "SPCX": "스페이스X", "PLTR": "팔란티어", "CRWV": "코어위브", "COIN": "코인베이스", "HOOD": "로빈후드", "SHOP": "쇼피파이",
      "RBLX": "로블록스", "ROKU": "로쿠", "TEM": "템퍼스 AI", "CRSP": "크리스퍼", "BEAM": "빔 테라퓨틱스", "ILMN": "일루미나",
      "LLY": "일라이 릴리", "V": "비자", "MA": "마스터카드", "NET": "클라우드플레어", "MU": "마이크론", "ORCL": "오라클",
      "UBER": "우버", "APH": "암페놀", "TSCO": "트랙터 서플라이", "DHI": "D.R. 호튼", "JPM": "JP모건", "UNH": "유나이티드헬스",
      "XOM": "엑슨모빌", "CVX": "셰브론", "COST": "코스트코", "WMT": "월마트", "HD": "홈디포", "GE": "GE 에어로스페이스",
      "CAT": "캐터필러", "NOW": "서비스나우", "CRM": "세일즈포스", "ADBE": "어도비", "INTU": "인튜이트", "ISRG": "인튜이티브 서지컬",
      "ASML": "ASML", "ARM": "ARM", "SNOW": "스노우플레이크", "DDOG": "데이터독", "CRWD": "크라우드스트라이크", "PANW": "팔로알토",
      "ZS": "지스케일러", "SQ": "블록", "XYZ": "블록", "PYPL": "페이팔", "DKNG": "드래프트킹스", "BABA": "알리바바", "PDD": "PDD",
      "CRCL": "서클", "BMNR": "비트마인", "TXN": "텍사스 인스트루먼트", "KLAC": "KLA", "LRCX": "램리서치", "AMAT": "어플라이드 머티리얼즈",
      "GEV": "GE 버노바", "VST": "비스트라", "CEG": "컨스텔레이션", "BRK.B": "버크셔", "ABBV": "애브비", "PFE": "화이자",
      "MRK": "머크", "RBRK": "루브릭", "RKT": "로켓 컴퍼니스", "CDNS": "케이던스", "INSM": "인스메드", "APP": "앱러빈", "CMG": "치폴레",
      "BLK": "블랙록", "RYAAY": "라이언에어", "FIX": "컴포트 시스템즈", "PM": "필립모리스", "BKNG": "부킹홀딩스", "COR": "센코라",
      "WDC": "웨스턴디지털", "AMT": "아메리칸 타워", "NXPI": "NXP", "TMUS": "T모바일", "CIEN": "시에나", "ARGX": "아젠엑스", "AUR": "오로라",
      "TWST": "트위스트 바이오", "INTC": "인텔", "STX": "시게이트", "PANW": "팔로알토", "GS": "골드만삭스", "BAC": "뱅크오브아메리카", "WFC": "웰스파고", "PG": "P&G", "KO": "코카콜라", "PEP": "펩시코"}


def get(url, timeout=40):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def us_days():
    """최근 미국 거래일(장 마감이 끝난 날만)."""
    j = json.loads(get("https://query1.finance.yahoo.com/v8/finance/chart/SPY?range=1mo&interval=1d"))
    ts = j["chart"]["result"][0]["timestamp"]
    now = datetime.now(NY)
    out = []
    for t in ts:
        d = datetime.fromtimestamp(t, NY).date()
        if d == now.date() and (now.hour, now.minute) < (17, 0):
            continue
        out.append(d.isoformat())
    return sorted(set(out))


def usd(v):
    v = abs(v)
    if v >= 1e8:
        eok, man = int(v // 1e8), int(round((v % 1e8) / 1e4))
        return "%d억%s$" % (eok, ("%s만" % format(man, ",")) if man else "")
    if v >= 1e4:
        return "%s만$" % format(int(round(v / 1e4)), ",")
    return "%s$" % format(int(round(v)), ",")


def md(d):
    return "%d/%d" % (int(d[5:7]), int(d[8:10]))


# ---------- ARK ----------
def ark_trades(start, end):
    ev = []
    pre = (date.fromisoformat(start) - timedelta(days=10)).isoformat()
    for f in ARK:
        try:
            tr = json.loads(get("https://arkfunds.io/api/v2/etf/trades?symbol=%s&date_from=%s&date_to=%s" % (f, start, end)))
            hold = json.loads(get("https://arkfunds.io/api/v2/etf/holdings?symbol=%s&date_from=%s" % (f, pre)))
        except Exception as e:
            print("ARK fail", f, e, flush=True)
            continue
        px = {}
        byd = {}
        for h in hold.get("holdings", []):
            if h.get("ticker") and h.get("share_price"):
                px[(h["ticker"], h["date"])] = h["share_price"]
                px.setdefault(h["ticker"], h["share_price"])
            if h.get("ticker"):
                byd.setdefault(h["date"], set()).add(h["ticker"])
        dates = sorted(byd)
        before = [d for d in dates if d < start]
        prev = byd[before[-1]] if before else None
        last = byd[dates[-1]] if dates else None
        n = 0
        for t in tr.get("trades", []):
            tk = (t.get("ticker") or "").strip()
            if not tk or not (start <= t["date"] <= end):
                continue
            p = px.get((tk, t["date"])) or px.get(tk)
            sgn = 1 if t["direction"].lower().startswith("b") else -1
            note = ""
            if sgn > 0 and prev is not None and last is not None and tk not in prev and tk in last:
                note = "신규"
            elif sgn < 0 and last is not None and tk not in last:
                note = "전량 매도"
            ev.append({"fund": f, "tk": tk, "name": t.get("company") or tk, "dir": sgn,
                       "usd": t["shares"] * p if p else None, "d": t["date"], "note": note})
            n += 1
        print("ARK", f, n, flush=True)
        time.sleep(0.3)
    return ev


# ---------- 보유 내역 스냅샷 ----------
def load_snap(f):
    try:
        return json.load(open(os.path.join(SNAP, f + ".json"), encoding="utf-8"))
    except Exception:
        return {}


def save_snap(f, snap):
    os.makedirs(SNAP, exist_ok=True)
    keep = dict(sorted(snap.items())[-40:])
    json.dump(keep, open(os.path.join(SNAP, f + ".json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def cg_fetch(f):
    b = get("https://www.capitalgroup.com/api/investments/investment-service/v1/etfs/%s/download/daily-holdings?audience=advisor&redirect=true" % f.lower())
    rows = xlsx_mini.rows(b, 1)
    asof = None
    for c in rows[0]:
        if c and str(c).startswith("As Of"):
            m, d, y = str(c).split()[-1].split("/")
            asof = "%s-%02d-%02d" % (y, int(m), int(d))
    hdr = rows[1]
    i_t, i_s, i_v, i_n, i_a = (hdr.index("Ticker"), hdr.index("Shares or Principal Amount"), hdr.index("Market Value"),
                               hdr.index("Security Name"), hdr.index("Asset Type"))
    hold = {}
    for r in rows[2:]:
        if len(r) <= max(i_t, i_s, i_v) or not r[i_t] or (r[i_a] or "") != "Equity":
            continue
        try:
            hold[str(r[i_t]).strip()] = [float(r[i_s]), float(r[i_v]), (r[i_n] or "").strip()]
        except (TypeError, ValueError):
            pass
    return asof, hold


def jpm_fetch(f):
    u = ("https://am.jpmorgan.com/FundsMarketingHandler/excel?type=dailyETFHoldings&cusip=%s&country=us&role=adv"
         "&fundType=N_ETF&locale=en-US&isUnderlyingHolding=false&isProxyHolding=false") % JPM[f]
    rows = xlsx_mini.rows(get(u), 0)
    asof = None
    for c in rows[0]:
        if c and "As of Date" in str(c):
            m, d, y = str(c).split()[-1].split("/")
            asof = "%s-%02d-%02d" % (y, int(m), int(d))
    hdr = rows[1]
    i_t, i_n, i_y, i_s, i_v = (hdr.index("Ticker"), hdr.index("Security Description"), hdr.index("Security Type"),
                               hdr.index("Shares/Par"), hdr.index("Market Value (USD)"))
    hold = {}
    for r in rows[2:]:
        if len(r) <= max(i_t, i_s, i_v) or not r[i_t] or "STOCK" not in str(r[i_y] or "").upper():
            continue
        try:
            hold[str(r[i_t]).strip()] = [float(r[i_s]), float(r[i_v]), (r[i_n] or "").strip()]
        except (TypeError, ValueError):
            pass
    return asof, hold


def ish_fetch(f):
    pid, slug = ISH[f]
    for u in ("https://www.ishares.com/us/products/%d/%s/1467271812596.ajax?fileType=csv&fileName=%s_holdings&dataType=fund" % (pid, slug, f),
              "https://www.ishares.com/us/products/%d/fund/1467271812596.ajax?fileType=csv&fileName=%s_holdings&dataType=fund" % (pid, f)):
        t = get(u).decode("utf-8-sig", "replace")
        if t.lstrip().startswith("<"):
            continue
        lines = t.splitlines()
        asof = None
        for ln in lines[:10]:
            if ln.startswith("Fund Holdings as of"):
                ds = ln.split(",", 1)[1].strip().strip('"')
                asof = datetime.strptime(ds, "%b %d, %Y").date().isoformat()
        start = next(i for i, ln in enumerate(lines) if ln.startswith("Ticker,"))
        hold = {}
        for r in csv.DictReader(lines[start:]):
            if (r.get("Asset Class") or "") != "Equity" or not r.get("Ticker"):
                continue
            try:
                hold[r["Ticker"].strip()] = [float(r["Quantity"].replace(",", "")), float(r["Market Value"].replace(",", "")), r["Name"].strip()]
            except (KeyError, ValueError, AttributeError):
                pass
        if hold:
            return asof, hold
    raise RuntimeError("iShares 보유 내역 파일을 받지 못함(웹페이지로 돌아옴)")


def avantis_fetch(f):
    t = get("https://www.avantisinvestors.com/avantis-investments/%s/" % AVANTIS[f], timeout=90).decode("utf-8", "replace")
    m = re.search(r'etfHoldingsAsOfDate:"(\d\d)/(\d\d)/(\d{4})"', t)
    asof = "%s-%s-%s" % (m.group(3), m.group(1), m.group(2)) if m else None
    i = t.find("etfHoldings:[{")
    if i < 0:
        raise RuntimeError("아반티스 보유 내역을 찾지 못함")
    j = t.find("],", i)
    seg = t[i:j if j > 0 else None]
    hold = {}
    for mm in re.finditer(r'\{name:"((?:[^"\\]|\\.)*)",ticker:"([^"]*)",securityType:"([^"]*)".*?shareQuantity:"([^"]*)".*?baseMarketValue:"([^"]*)"', seg):
        name, tk, ty, sh, mv = mm.groups()
        if not tk or "STOCK" not in ty.upper():
            continue
        try:
            hold[tk.strip()] = [float(sh), float(mv), name.strip()]
        except ValueError:
            pass
    if len(hold) < 20:
        raise RuntimeError("아반티스 보유 종목 수가 너무 적음(%d)" % len(hold))
    return asof, hold


def grny_fetch(f):
    t = get(GRNY_URL, timeout=60).decode("utf-8", "replace")
    m = re.search(r'[Aa]s of\s*<time[^>]*datetime="(\d{4}-\d{2}-\d{2})"', t) or re.search(r'datetime="(\d{4}-\d{2}-\d{2})"', t)
    asof = m.group(1) if m else None
    i = t.find('<table id="holding-tables"')
    if i < 0:
        raise RuntimeError("GRNY 보유 내역 표를 찾지 못함")
    tb = t[i:t.find("</table>", i)]
    hold = {}
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S):
        tds = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<!--.*?-->", "", x, flags=re.S))).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(tds) < 7:
            continue
        try:
            hold[tds[0]] = [float(tds[5].replace(",", "")), float(tds[6].replace("$", "").replace(",", "")), tds[2]]
        except ValueError:
            pass
    if len(hold) < 10:
        raise RuntimeError("GRNY 보유 종목 수가 너무 적음(%d)" % len(hold))
    return asof, hold


def snap_trades(f, snap, start, end):
    """기간 첫날 전 마지막 보유 → 기간 안 마지막 보유 비교."""
    ds = sorted(snap)
    before = [d for d in ds if d < start]
    inside = [d for d in ds if start <= d <= end]
    if not inside:
        return [], None
    base = before[-1] if before else (inside[0] if len(inside) > 1 else None)
    last = inside[-1]
    if not base or base == last:
        return [], None
    a, b = snap[base], snap[last]
    ratios = [b[t][0] / a[t][0] for t in a if t in b and a[t][0] > 0]
    k = statistics.median(ratios) if ratios else 1.0
    ev = []
    for t in set(a) | set(b):
        s0 = a.get(t, [0, 0, ""])[0] * k
        s1 = b.get(t, [0, 0, ""])[0]
        px = (b[t][1] / b[t][0]) if t in b and b[t][0] else ((a[t][1] / a[t][0]) if t in a and a[t][0] else None)
        diff = s1 - s0
        if px is None or abs(diff) * px < 3e5:
            continue
        if s0 > 0 and s1 > 0 and abs(s1 / s0 - 1) < 0.03:
            continue
        name = (b.get(t) or a.get(t))[2]
        note = "신규" if s0 == 0 else ("전량 매도" if s1 == 0 else "")
        ev.append({"fund": f, "tk": t, "name": name, "dir": 1 if diff > 0 else -1, "usd": diff * px, "d": last, "note": note})
    return ev, (base, last, k)


def short_name(tk, name):
    if tk in KO:
        return KO[tk]
    w = [x for x in name.replace(",", " ").split() if x.upper() not in ("INC", "CORP", "CO", "LTD", "PLC", "CLASS", "CL", "A", "COMMON", "STOCK", "HOLDINGS", "GROUP", "SHS", "ADR")]
    return " ".join(w[:2]).title() or tk


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "etf_flows.json")
    days = us_days()
    win = days[-NDAYS:]
    start, end = win[0], win[-1]
    print("window", win, flush=True)
    events, cover, errors = [], {}, []

    ev = ark_trades(start, end)
    events += ev
    for f in ARK:
        got = [e for e in ev if e["fund"] == f]
        cover[f] = {"from": start, "to": end, "src": "ARK 일일 매매 공시", "n": len(got)}

    first_snap = {}
    for f, fetch in [(x, cg_fetch) for x in CG] + [(x, jpm_fetch) for x in JPM] + [(x, ish_fetch) for x in ISH] + [("GRNY", grny_fetch)] + [(x, avantis_fetch) for x in AVANTIS]:
        snap = load_snap(f)
        try:
            asof, hold = fetch(f)
            if not asof:
                asof = win[-1]
            if asof and hold:
                snap[asof] = hold
                save_snap(f, snap)
        except Exception as e:
            errors.append("%s: %s" % (f, e))
            print("snap fail", f, e, flush=True)
        if snap:
            first_snap[f] = min(snap)
        ev, info = snap_trades(f, snap, start, end)
        events += ev
        if info:
            cover[f] = {"from": info[0], "to": info[1], "src": "보유 내역 비교", "n": len(ev), "flow_ratio": round(info[2], 4)}
        elif snap:
            cover[f] = {"from": None, "to": max(snap), "src": "보유 내역 쌓는 중", "n": 0}
        time.sleep(0.3)

    # 자동 집계가 덮지 못하는 날짜는 보도 기반 기록(etf_manual.json)으로 채운다
    try:
        man = json.load(open(os.path.join(ROOT, "etf_manual.json"), encoding="utf-8")).get("events", [])
    except Exception:
        man = []
    nman = 0
    for m in man:
        f, d = m["fund"], m["d"]
        if not (start <= d <= end) or f in ARK or f not in MGR:
            continue
        if f in first_snap and d > first_snap[f]:
            continue
        events.append({"fund": f, "tk": m["tk"], "name": m.get("name") or m["tk"], "dir": m["dir"], "usd": m.get("usd"),
                       "d": d, "note": m.get("note", "")})
        c = cover.setdefault(f, {"from": None, "to": None, "src": "", "n": 0})
        c["n"] = c.get("n", 0) + 1
        c["manual"] = c.get("manual", 0) + 1
        c["src"] = (c.get("src") or "") + ("" if "보도" in (c.get("src") or "") else " + 보도")
        nman += 1
    print("manual merged", nman, flush=True)

    def txt(lst):
        if not lst:
            return "·"
        per = {}
        for e in lst:
            per.setdefault(e["fund"], []).append(e)
        parts = []
        for f, xs in sorted(per.items(), key=lambda kv: -sum(abs(x["usd"] or 0) for x in kv[1])):
            v = sum(abs(x["usd"] or 0) for x in xs)
            ds = sorted({md(x["d"]) for x in xs})
            note = next((x["note"] for x in xs if x["note"]), "")
            parts.append("%s %s%s(%s)" % (f, (note + " ") if note else "", usd(v) if v else "", "·".join(ds)))
        return ", ".join(parts)

    def tot(lst):
        return sum(abs(e["usd"] or 0) for e in lst)

    by = {}
    for e in events:
        by.setdefault(e["tk"], []).append(e)
    cats = {"new": [], "inc": [], "multi": [], "dec": [], "exit": []}
    for tk, es in by.items():
        name = es[0]["name"]
        label = "%s (%s)" % (short_name(tk, name), tk)
        buy = [e for e in es if e["dir"] > 0]
        sell = [e for e in es if e["dir"] < 0]
        b_new = [e for e in buy if e["note"] == "신규"]
        b_inc = [e for e in buy if e["note"] != "신규"]
        s_exit = [e for e in sell if e["note"] == "전량 매도"]
        s_dec = [e for e in sell if e["note"] != "전량 매도"]
        if b_new:
            cats["new"].append((tot(b_new), [label, txt(b_new), txt(sell), "신규 편입", 1, "new"]))
        if b_inc and tot(b_inc) >= 1e6:
            cats["inc"].append((tot(b_inc), [label, txt(b_inc), txt(sell), "보유 증가", 1, "inc"]))
        mb = {MGR[e["fund"]] for e in buy}
        if len(mb) >= 2:
            sig = "%d개 운용사 동시 매수" % len(mb)
            if sell:
                sig += "(매도 병존)"
            cats["multi"].append((tot(buy) + 0.0, [label, txt(buy), txt(sell), sig, 1, "multi"]))
        if s_dec and tot(s_dec) >= 1e6:
            cats["dec"].append((tot(s_dec), [label, txt(buy), txt(s_dec), "보유 감소", -1, "dec"]))
        if s_exit and (tot(s_exit) >= 5e5 or (tot(s_exit) == 0 and not buy)):
            cats["exit"].append((tot(s_exit), [label, txt(buy), txt(s_exit), "완전 편출", -1, "exit"]))
    LIM = {"new": 12, "inc": 12, "multi": 15, "dec": 12, "exit": 12}
    rows, counts = [], {}
    for c in ("new", "inc", "multi", "dec", "exit"):
        lst = sorted(cats[c], key=lambda x: -x[0])
        counts[c] = len(lst)
        rows += [r for _, r in lst[:LIM[c]]]
    main_rows, ark_rows = [r for r in rows if r[5] == "multi"], []
    out_rows = rows
    active = sorted(f for f, c in cover.items() if c.get("n"))
    out = {
        "updated": datetime.now(KST).strftime("%Y-%m-%dT%H:%M+09:00"),
        "window": win, "label": "%s~%s" % (md(start), md(end)),
        "rows": out_rows, "counts": counts, "n_common": len(main_rows), "n_ark": 0, "ndays": NDAYS,
        "active": active, "cover": cover, "errors": errors[:10], "manual": nman,
    }
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("saved", out["label"], "common", len(main_rows), "ark", len(ark_rows), "active", active, flush=True)


if __name__ == "__main__":
    main()
