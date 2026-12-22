"""D램·NAND 현물·계약가격 이력(dram_nand.json) 수집.
- 현물(일별): DRAMeXchange 첫 화면(DRAM Spot Price·Flash Spot Price 표)을 지금 시점 + 웹 아카이브(웨이백머신) 저장본에서 읽음
- 계약(반월·월별): TrendForce 가격 페이지(DRAM Contract Price·NAND Flash Contract Price 표) 지금 시점 + 웹 아카이브 저장본
같은 날짜·같은 품목은 나중에 읽은 값으로 덮어쓰고, 저장본이 없는 날은 비워 둔다(지어내지 않음).
사용: python3 scripts/dram_nand.py [--backfill]   (--backfill: 2024-12 이후 저장본 전부, 아니면 최근 21일)"""
import json, re, sys, time, html, urllib.request, urllib.parse
from datetime import datetime, timezone, timedelta, date
KST = timezone(timedelta(hours=9))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36", "Accept-Language": "en"}
PATH = "dram_nand.json"
T0 = time.time(); BUDGET = 38 * 60
MON = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
# 키 → (표시 이름, 종류, 단위)
META = {
 "s_ddr5_16g": ("DDR5 16Gb (2Gx8) 4800/5600", "spot", "달러/개"),
 "s_ddr4_16g": ("DDR4 16Gb (2Gx8) 3200", "spot", "달러/개"),
 "s_ddr4_16g1": ("DDR4 16Gb (1Gx16) 3200", "spot", "달러/개"),
 "s_ddr4_8g": ("DDR4 8Gb (1Gx8) 3200", "spot", "달러/개"),
 "s_nand_64": ("NAND MLC 64Gb 8GBx8", "spot", "달러/개"),
 "s_nand_32": ("NAND MLC 32Gb 4GBx8", "spot", "달러/개"),
 "s_nand_512tlc": ("NAND 512Gb TLC 웨이퍼", "spot", "달러/개"),
 "c_ddr5_16g": ("DDR5 16Gb (2Gx8)", "contract", "달러/개"),
 "c_ddr5_8so": ("DDR5 8GB SO-DIMM", "contract", "달러/모듈"),
 "c_ddr4_16g": ("DDR4 16Gb 2Gx8", "contract", "달러/개"),
 "c_ddr4_8g": ("DDR4 8Gb 1Gx8", "contract", "달러/개"),
 "c_ddr4_16so": ("DDR4 16GB SO-DIMM", "contract", "달러/모듈"),
 "c_nand_128": ("NAND 128Gb 16Gx8 MLC", "contract", "달러/개"),
 "c_nand_64": ("NAND 64Gb 8Gx8 MLC", "contract", "달러/개"),
 "c_nand_32": ("NAND 32Gb 4Gx8 MLC", "contract", "달러/개"),
}
SPOT_RX = [(r"^DDR5 16Gb? \(2Gx8\) ?4800/5600$", "s_ddr5_16g"), (r"^DDR4 16Gb? \(2Gx8\) ?3200$", "s_ddr4_16g"),
           (r"^DDR4 16Gb? \(1Gx16\) ?3200$", "s_ddr4_16g1"), (r"^DDR4 8Gb? \(1Gx8\) ?3200$", "s_ddr4_8g")]
WAFER_RX = [(r"^(TLC )?512Gb( TLC)?( Wafer)?$", "s_nand_512tlc")]
FLASH_RX = [(r"^MLC 64Gb 8GBx8$", "s_nand_64"), (r"^MLC 32Gb 4GBx8$", "s_nand_32")]
DRC_RX = [(r"^DDR5 16Gb? \(2Gx8\)$", "c_ddr5_16g"), (r"^DDR5 8GB SO-DIMM$", "c_ddr5_8so"), (r"^DDR4 16Gb? \(?2Gx8\)?$", "c_ddr4_16g"),
          (r"^DDR4 8Gb? \(?1Gx8\)?$", "c_ddr4_8g"), (r"^DDR4 16GB SO-DIMM$", "c_ddr4_16so")]
NFC_RX = [(r"^NAND 128Gb 16Gx8 MLC$", "c_nand_128"), (r"^NAND 64Gb 8Gx8 MLC$", "c_nand_64"), (r"^NAND 32Gb 4Gx8 MLC$", "c_nand_32")]
SECS = [("DRAM Spot Price", "dspot"), ("Flash Spot Price", "fspot"), ("NAND Flash Spot Price", "fspot"), ("DRAM Contract Price", "dcon"), ("NAND Flash Contract Price", "fcon"),
        ("Module Spot Price", "other"), ("GDDR Spot Price", "other"), ("LPDDR Spot Price", "other"), ("Wafer Spot Price", "wspot"), ("NAND Flash Wafer Spot", "wspot"), ("Memory Card", "other"),
        ("Mobile DRAM Contract", "other"), ("eMMC", "other"), ("SSD", "other"), ("NAND Flash Wafer Contract", "other"), ("PC-Client OEM", "other")]
def get(u, tries=3, t=60):
    err = None
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read().decode("utf-8", "replace")
        except Exception as e:
            err = e; time.sleep(2 + 3 * i)
    raise err
def to_text(h):
    h = re.sub(r"(?s)<(script|style).*?</\1>", "", h); h = re.sub(r"(?s)<!--.*?-->", "", h)
    h = re.sub(r"<br\s*/?>", " ", h); h = re.sub(r"</(td|th|tr|div|p|h\d|li|a|span)>", "\n", h); h = re.sub(r"<[^>]+>", "\n", h)
    h = html.unescape(h)
    return [re.sub(r"\s+", " ", x).strip() for x in h.split("\n") if x.strip()]
NUM = re.compile(r"^-?[\d,]+(\.\d+)?$")
def fnum(x):
    try: return float(x.replace(",", ""))
    except Exception: return None
def pdate(s):
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m: return "%s-%s-%s" % m.groups()
    m = re.search(r"([A-Z][a-z]{2})\.?\s*(\d{1,2}),?\s*(\d{4})", s)
    if m and m.group(1) in MON: return "%04d-%02d-%02d" % (int(m.group(3)), MON[m.group(1)], int(m.group(2)))
    return None
def parse(h):
    """→ [(key, date, lo, hi, avg)]"""
    tk = to_text(h); out = []; sec = None; sdate = None; i = 0; n = len(tk)
    while i < n:
        x = tk[i]
        hit = next((c for t, c in SECS if x.startswith(t) and len(x) < 90), None)
        if hit and "Last Update" not in x:
            sec = hit; sdate = None; i += 1; continue
        if "Last" in x and "Update" in x and sec:
            d = pdate(x)
            if d: sdate = d
            i += 1; continue
        if sec in ("dspot", "fspot", "wspot", "dcon", "fcon") and sdate and not NUM.match(x) and "%" not in x and i + 3 < n:
            nums = []; j = i + 1
            while j < n and len(nums) < 6 and (NUM.match(tk[j])):
                nums.append(fnum(tk[j])); j += 1
            nm = re.sub(r"\s+", " ", x).strip()
            if sec in ("dspot", "fspot", "wspot") and len(nums) >= 5:
                rx = SPOT_RX if sec == "dspot" else (WAFER_RX if sec == "wspot" else FLASH_RX)
                for r, k in rx:
                    if re.match(r, nm):
                        lo, hi, avg = nums[1], nums[0], nums[4]
                        out.append((k, sdate, lo, hi, avg)); break
            elif sec in ("dcon", "fcon") and len(nums) >= 3:
                rx = DRC_RX if sec == "dcon" else NFC_RX
                for r, k in rx:
                    if re.match(r, nm):
                        out.append((k, sdate, nums[1], nums[0], nums[2])); break
            i = j if nums else i + 1; continue
        i += 1
    return out
def load():
    try: return json.load(open(PATH, encoding="utf-8"))
    except Exception: return {"series": {}, "done": []}
def add(db, recs):
    n = 0
    for k, d, lo, hi, avg in recs:
        if avg is None or not (0 < avg < 100000): continue
        s = db["series"].setdefault(k, {"name": META[k][0], "kind": META[k][1], "u": META[k][2], "p": {}})
        if s["p"].get(d) != [round(avg, 3), lo, hi]: s["p"][d] = [round(avg, 3), lo, hi]; n += 1
    return n
def cdx(url, frm):
    u = "http://web.archive.org/cdx/search/cdx?url=%s&from=%s&output=json&fl=timestamp,original&filter=statuscode:200&collapse=timestamp:8" % (urllib.parse.quote(url, safe=""), frm)
    try: return json.loads(get(u, 3, 90))[1:]
    except Exception as e:
        print("cdx fail", url, e, flush=True); return []
SRC = ["dramexchange.com/", "trendforce.com/price/dram/dram_spot", "trendforce.com/price/dram/dram_contract", "trendforce.com/price/flash/flash_contract", "trendforce.com/price/flash/flash_spot", "trendforce.com/price/flash/wafer_spot"]
LIVE = ["https://www.dramexchange.com/", "https://www.trendforce.com/price/dram/dram_spot", "https://www.trendforce.com/price/flash/flash_contract", "https://www.trendforce.com/price/flash/wafer_spot"]
def main():
    backfill = "--backfill" in sys.argv
    db = load(); done = set(db.get("done", [])); errs = []
    for u in LIVE:
        try:
            r = parse(get(u)); c = add(db, r); print("live", u, len(r), "rows", c, "new", flush=True)
        except Exception as e:
            errs.append("live %s: %s" % (u, e)); print("live fail", u, e, flush=True)
    frm = "20241201" if backfill else (date.today() - timedelta(days=21)).strftime("%Y%m%d")
    jobs = []
    for s in SRC:
        for ts, orig in cdx(s, frm):
            key = "%s|%s%s" % (ts[:8], s, "|w" if s == "dramexchange.com/" else "")
            if key in done: continue
            jobs.append((ts, orig, key))
    print("jobs", len(jobs), flush=True)
    for ts, orig, key in sorted(jobs, key=lambda x: x[0], reverse=True):
        if time.time() - T0 > BUDGET: print("budget stop", flush=True); break
        try:
            h = get("http://web.archive.org/web/%sid_/%s" % (ts, orig), 3, 75)
            r = parse(h); c = add(db, r); done.add(key)
            print(ts, orig[-28:], len(r), "rows", c, "new", flush=True)
        except Exception as e:
            errs.append("%s %s: %s" % (ts, orig, e)); print("snap fail", ts, e, flush=True)
        time.sleep(0.8)
    cut = (date.today() - timedelta(days=760)).isoformat()
    for s in db["series"].values():
        s["p"] = {d: v for d, v in sorted(s["p"].items()) if d >= cut}
    db["done"] = sorted(done)[-3000:]
    db["updated"] = datetime.now(KST).strftime("%Y-%m-%dT%H:%M:%S+09:00")
    db["errors"] = errs[:15]
    json.dump(db, open(PATH, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("ok", {k: (len(v["p"]), max(v["p"]) if v["p"] else None) for k, v in db["series"].items()}, flush=True)
if __name__ == "__main__":
    main()
