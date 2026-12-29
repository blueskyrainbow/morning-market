"""테마 초기 신호 5종 → theme.json
거래량 급증(야후 일봉 거래량 ÷ 직전 20일 평균), 시장 대비 상대강도(테마 바스켓 ÷ 지수), 업종 상승 확산도(50일선 위 비율,
네이버 업종 상승·하락 종목 수, 미국 SPDR 업종 ETF), 산업정책·예산 뉴스와 이익·실적 전망 기사(구글 뉴스 한국어)."""
import json, sys, time, re, urllib.request
from datetime import datetime, timezone, timedelta
sys.path.insert(0, "scripts")
import company as cp
KST = timezone(timedelta(hours=9))
# id, 이름, 미국 [(티커, 이름)], 한국 [(코드, 이름)], 정책 검색어, 실적 검색어
T = [
 ("ai", "AI 모델·소프트웨어", [("MSFT","마이크로소프트"),("GOOGL","알파벳"),("META","메타"),("PLTR","팔란티어"),("NOW","서비스나우")],
  [("035420.KS","네이버"),("035720.KS","카카오"),("012510.KS","더존비즈온")], "AI 인공지능", "AI 소프트웨어 클라우드"),
 ("chip", "AI 반도체·메모리", [("NVDA","엔비디아"),("AVGO","브로드컴"),("AMD","AMD"),("MU","마이크론"),("TSM","TSMC")],
  [("005930.KS","삼성전자"),("000660.KS","SK하이닉스"),("042700.KS","한미반도체"),("058470.KQ","리노공업")], "반도체", "반도체 메모리 HBM"),
 ("dc", "데이터센터·전력", [("VRT","버티브"),("GEV","GE 버노바"),("ETN","이튼"),("CEG","컨스텔레이션"),("VST","비스트라")],
  [("010120.KS","LS ELECTRIC"),("267260.KS","HD현대일렉트릭"),("298040.KS","효성중공업"),("034020.KS","두산에너빌리티")], "전력망 데이터센터 원전", "전력기기 변압기 데이터센터"),
 ("robot", "로봇·피지컬 AI", [("TSLA","테슬라"),("ISRG","인튜이티브"),("SYM","심보틱"),("TER","테러다인"),("ROK","록웰")],
  [("454910.KS","두산로보틱스"),("277810.KQ","레인보우로보틱스"),("108490.KQ","로보티즈"),("058610.KQ","에스피지")], "로봇 휴머노이드 피지컬 AI", "로봇 휴머노이드"),
 ("sec", "사이버 보안", [("CRWD","크라우드스트라이크"),("PANW","팔로알토"),("FTNT","포티넷"),("ZS","지스케일러"),("NET","클라우드플레어")],
  [("053800.KQ","안랩"),("136540.KQ","윈스"),("150900.KQ","파수"),("263860.KQ","지니언스")], "사이버 보안 해킹 정보보호", "사이버 보안 보안주"),
 ("space", "우주·방산", [("RKLB","로켓랩"),("LMT","록히드마틴"),("NOC","노스럽그러먼"),("ASTS","AST 스페이스모바일"),("AVAV","에어로바이런먼트")],
  [("012450.KS","한화에어로스페이스"),("079550.KS","LIG넥스원"),("047810.KS","한국항공우주"),("064350.KS","현대로템")], "우주항공 방산 위성", "방산 우주항공"),
 ("bio", "바이오·헬스케어", [("LLY","일라이릴리"),("NVO","노보노디스크"),("VRTX","버텍스"),("AMGN","암젠"),("REGN","리제네론")],
  [("207940.KS","삼성바이오로직스"),("196170.KQ","알테오젠"),("000100.KS","유한양행"),("128940.KS","한미약품")], "바이오 신약 제약", "바이오 제약 신약"),
 ("energy", "배터리·에너지 전환", [("FSLR","퍼스트솔라"),("BE","블룸에너지"),("NEE","넥스트에라"),("ALB","앨버말"),("ENPH","엔페이즈")],
  [("373220.KS","LG에너지솔루션"),("006400.KS","삼성SDI"),("247540.KQ","에코프로비엠"),("336260.KS","두산퓨얼셀")], "배터리 ESS 수소 에너지", "2차전지 배터리 ESS"),
 ("quantum", "양자·광통신", [("IONQ","아이온큐"),("RGTI","리게티"),("QBTS","디웨이브"),("LITE","루멘텀"),("COHR","코히런트")],
  [("046970.KQ","우리로"),("189300.KQ","인텔리안테크")], "양자컴퓨터 양자 광통신", "양자컴퓨팅 광통신"),
]
SECT = [("XLK","정보기술"),("XLC","커뮤니케이션"),("XLY","경기소비재"),("XLF","금융"),("XLV","헬스케어"),("XLI","산업재"),("XLE","에너지"),
        ("XLB","소재"),("XLU","유틸리티"),("XLP","필수소비재"),("XLRE","부동산")]
BENCH = {"US": ("^GSPC", "S&P 500"), "KR": ("^KS11", "코스피")}
def bars(sym):
    for host in ("query1", "query2"):
        try:
            j = json.loads(cp.get(f"https://{host}.finance.yahoo.com/v8/finance/chart/{sym}?range=6mo&interval=1d"))
            r = j["chart"]["result"][0]; ts = r["timestamp"]; q = r["indicators"]["quote"][0]
            tz = timezone(timedelta(seconds=r["meta"].get("gmtoffset", 0)))
            rows = [(datetime.fromtimestamp(t, tz).strftime("%Y-%m-%d"), c, v) for t, c, v in zip(ts, q["close"], q["volume"]) if c]
            reg = r["meta"].get("currentTradingPeriod", {}).get("regular", {}); now = time.time()
            live = bool(reg) and reg.get("start", 0) <= now <= reg.get("end", 0)
            today = datetime.fromtimestamp(now, tz).strftime("%Y-%m-%d")
            if live and len(rows) > 1 and rows[-1][0] == today:
                rows = rows[:-1]  # 장중이면 오늘의 미완성 봉만 제외(지수처럼 오늘 봉이 없으면 그대로)
            # 일봉이 늦게 채워지면 마지막 장 마감 시세로 보완
            m = r["meta"]; mt = m.get("regularMarketTime"); mp = m.get("regularMarketPrice")
            if mt and mp and rows and not live:
                md = datetime.fromtimestamp(mt, tz).strftime("%Y-%m-%d")
                if md > rows[-1][0]: rows.append((md, mp, m.get("regularMarketVolume") or 0))
            return rows
        except Exception as e:
            print("bars fail", sym, host, e, flush=True); time.sleep(1)
    return None
def r1(x): return None if x is None else round(x, 2)
def pct(a, b): return (a / b - 1) * 100 if b else None
def stock(sym, name, mkt):
    b = bars(sym)
    if not b or len(b) < 30: return None, None
    c = [x[1] for x in b]; v = [x[2] or 0 for x in b]
    av = sum(v[-21:-1]) / 20 if len(v) > 21 else 0
    ma50 = sum(c[-50:]) / min(50, len(c)); ma20 = sum(c[-20:]) / 20
    d = {"tk": sym.split(".")[0], "name": name, "mkt": mkt, "date": b[-1][0], "px": r1(c[-1]), "chg": r1(pct(c[-1], c[-2])),
         "r5": r1(pct(c[-1], c[-6])), "r21": r1(pct(c[-1], c[-22])), "r63": r1(pct(c[-1], c[-64])) if len(c) > 64 else None,
         "volx": r1(v[-1] / av) if av else None, "vol": int(v[-1]), "a50": c[-1] > ma50, "a20": c[-1] > ma20,
         "a50_5": (c[-6] > sum(c[-55:-5]) / 50) if len(c) > 56 else None, "hi": r1(pct(c[-1], max(c[-120:])))}
    return d, b
def basket(series, bench):
    """종목별 종가열을 동일비중 일수익률 평균으로 합친 지수(마지막 64일, 시작 100)."""
    n = 64; rets = []
    ms = [{x[0]: x[1] for x in s} for s in series if s and len(s) >= n]
    if not ms or not bench: return None, None
    bm = {x[0]: x[1] for x in bench}
    ds = sorted(d for d in bm if all(d in m for m in ms))[-n:]   # 지수와 모든 종목에 값이 있는 날짜만
    if len(ds) < n: return None, None
    for m in ms:
        c = [m[d] for d in ds]
        rets.append([c[i] / c[i - 1] - 1 for i in range(1, n)])
    idx = [100.0]
    for i in range(n - 1): idx.append(idx[-1] * (1 + sum(r[i] for r in rets) / len(rets)))
    return idx, [bm[d] for d in ds]
def rs_calc(bk, bc):
    if not bk or not bc: return None
    bi = [bc[i] / bc[0] * 100 for i in range(64)]
    rs = [bk[i] / bi[i] * 100 for i in range(64)]
    return {"b21": r1(pct(bi[-1], bi[-22])), "b63": r1(pct(bi[-1], bi[0])), "k21": r1(pct(bk[-1], bk[-22])), "k63": r1(pct(bk[-1], bk[0])),
            "rs21": r1(pct(rs[-1], rs[-22])), "rs63": r1(pct(rs[-1], rs[0])), "hi": rs[-1] >= max(rs) - 1e-9, "line": [round(x, 2) for x in rs[::3] + ([rs[-1]] if 63 % 3 else [])]}
POL = r"정책|예산|규제|법안|법|지원|육성|보조금|세액공제|R&D|정부|국회|장관|관세|수출 통제|제재|인허가|국가|전략|프로젝트|투자 계획|펀드"
POLCAT = [("예산·지원", r"예산|지원|보조금|세액공제|R&D|육성|펀드|투자 계획"), ("규제·법안", r"규제|법안|법|인허가|제재"), ("관세·통제", r"관세|수출 통제|통제"), ("정부 전략", r"정부|국가|전략|장관|국회|프로젝트")]
def polcat(t):
    for k, rx in POLCAT:
        if re.search(rx, t): return k
    return "정책"
UP = r"상향|서프라이즈|상회|호조|호실적|사상 최대|최대 실적|어닝 서프|증가 전망|개선|흑자 전환|흑자전환|예상 웃|웃돌"
DN = r"하향|쇼크|하회|부진|감소 전망|적자|악화|예상 밑|밑돌|둔화|실망"
def epsnews(q):
    rs = cp.news(q, n=40, want=r"(?i)실적|이익|영업이익|컨센서스|가이던스|목표가|목표주가|어닝|EPS|매출", drop=cp.IND_DROP)
    out = []
    for r in rs:
        u = bool(re.search(UP, r["t"])); d = bool(re.search(DN, r["t"]))
        r["dir"] = 1 if u and not d else (-1 if d and not u else 0)
        out.append(r)
    return out
def main(path):
    try: old = json.load(open(path, encoding="utf-8"))
    except Exception: old = {}
    olds = {t["id"]: t for t in old.get("themes", [])}
    bench = {}
    for k, (s, n) in BENCH.items():
        bench[k] = bars(s); time.sleep(0.3)
    themes = []; vol = []
    for tid, name, us, kr, pq, eq in T:
        o = olds.get(tid, {}); sts = []; ser = {"US": [], "KR": []}
        for mkt, lst in (("US", us), ("KR", kr)):
            for sym, nm in lst:
                d, b = stock(sym, nm, mkt); time.sleep(0.25)
                if d: sts.append(d); ser[mkt].append(b)
                else: print("no data", sym, flush=True)
        rs = {}
        for mkt in ("US", "KR"):
            x = rs_calc(*basket(ser[mkt], bench[mkt])) if ser[mkt] else None
            if x: x["bench"] = BENCH[mkt][1]; rs[mkt] = x
        n = len(sts) or 1
        br = {"n": len(sts), "a50": round(sum(1 for s in sts if s["a50"]) / n * 100), "a20": round(sum(1 for s in sts if s["a20"]) / n * 100),
              "up": round(sum(1 for s in sts if (s["chg"] or 0) > 0) / n * 100),
              "a50_5": round(sum(1 for s in sts if s["a50_5"]) / n * 100)}
        for s in sts:
            if s["volx"] and s["volx"] >= 1.5: vol.append({**s, "theme": name, "tid": tid})
        try: pol = [{**r, "cat": polcat(r["t"])} for r in cp.news(f"({pq}) (정부 OR 예산 OR 정책 OR 지원 OR 규제 OR 법안 OR 관세)", n=40, want=POL, drop=cp.IND_DROP)][:6]
        except Exception as e: print("pol fail", tid, e, flush=True); pol = o.get("policy", [])
        time.sleep(0.8)
        try: en = epsnews(f"({eq}) (실적 OR 영업이익 OR 컨센서스 OR 가이던스 OR 목표주가) (상향 OR 하향 OR 서프라이즈 OR 쇼크)")
        except Exception as e: print("eps fail", tid, e, flush=True); en = o.get("eps", {}).get("news", [])
        time.sleep(0.8)
        eps = {"up": sum(1 for r in en if r["dir"] > 0), "down": sum(1 for r in en if r["dir"] < 0), "n": len(en),
               "news": sorted([r for r in en if r["dir"] != 0], key=lambda x: x["d"], reverse=True)[:6]}
        themes.append({"id": tid, "name": name, "stocks": sts, "rs": rs, "breadth": br, "policy": pol, "eps": eps})
        print(tid, len(sts), br, {k: (v["rs21"], v["hi"]) for k, v in rs.items()}, len(pol), eps["up"], eps["down"], flush=True)
    vol.sort(key=lambda s: -s["volx"])
    # 미국 SPDR 업종 ETF vs S&P 500
    sect = []
    spx = bench["US"]
    for s, nm in SECT:
        d, b = stock(s, nm, "US"); time.sleep(0.25)
        if not d: continue
        d["rel21"] = r1(d["r21"] - pct(spx[-1][1], spx[-22][1])) if d["r21"] is not None and spx and len(spx) > 22 else None
        sect.append(d)
    # 네이버 업종(한국): 상승·하락 종목 수
    kri = None
    try:
        h = {"User-Agent": cp.UA["User-Agent"], "Accept": "application/json", "Referer": "https://m.stock.naver.com/"}
        j = json.loads(urllib.request.urlopen(urllib.request.Request("https://m.stock.naver.com/api/stocks/industry?page=1&pageSize=100", headers=h), timeout=30).read().decode("utf-8"))
        g = j["groups"]; ri = sum(int(x["riseCount"]) for x in g); fa = sum(int(x["fallCount"]) for x in g); st = sum(int(x["steadyCount"]) for x in g)
        gs = sorted([{"name": x["name"], "chg": float(x["changeRate"]), "rise": int(x["riseCount"]), "fall": int(x["fallCount"]), "n": int(x["totalCount"])} for x in g], key=lambda x: -x["chg"])
        kri = {"rise": ri, "fall": fa, "steady": st, "groups": len(g), "up_groups": sum(1 for x in gs if x["chg"] > 0), "top": gs[:5], "bottom": gs[-5:][::-1], "at": datetime.now(KST).strftime("%Y-%m-%d %H:%M")}
    except Exception as e:
        print("kr industry fail", e, flush=True); kri = old.get("kr_industry")
    out = {"updated": datetime.now(KST).strftime("%Y-%m-%dT%H:%M:%S+09:00"), "bench": {k: {"name": BENCH[k][1], "date": bench[k][-1][0] if bench[k] else None} for k in bench},
           "themes": themes, "volume": vol[:30], "us_sectors": sect, "kr_industry": kri}
    if len(themes) >= 5:
        json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "theme.json")
