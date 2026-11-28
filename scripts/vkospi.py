"""VKOSPI(코스피200 변동성지수) 일별 종가를 vkospi.json으로 저장.
1순위: 한국거래소 KRX 정보데이터시스템(공식), 2순위: investing.com 화면 값. 표준 라이브러리만 사용."""
import http.cookiejar, json, re, sys, urllib.parse, urllib.request
from datetime import datetime, timezone, timedelta

KST = timezone(timedelta(hours=9))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
log = []
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def req(url, data=None, ref=None):
    h = {"User-Agent": UA, "Accept": "application/json, text/javascript, text/html, */*; q=0.01", "Accept-Language": "ko-KR,ko;q=0.9"}
    if ref:
        h["Referer"] = ref
    if data is not None:
        h["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"
        h["X-Requested-With"] = "XMLHttpRequest"
        data = urllib.parse.urlencode(data).encode()
    with op.open(urllib.request.Request(url, data=data, headers=h), timeout=40) as r:
        return r.read().decode("utf-8", "replace")


def num(x):
    try:
        return float(str(x).replace(",", ""))
    except Exception:
        return None


def krx():
    ref = "https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201030101"
    try:
        req(ref)
    except Exception as e:
        log.append("krx loader: %s" % e)
    api = "https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd"
    end = datetime.now(KST)
    start = end - timedelta(days=400)
    s, e = start.strftime("%Y%m%d"), end.strftime("%Y%m%d")
    # 1) 파생상품지수 finder 에서 VKOSPI 코드 찾기
    code, fb = None, None
    for bld in ["dbms/comm/finder/finder_drvidx", "dbms/comm/finder/finder_drvprodidx", "dbms/comm/finder/finder_derividx", "dbms/comm/finder/finder_equidx"]:
        for mk in ["", "1", "2", "3", "4", "5", "6"]:
            try:
                t = req(api, {"bld": bld, "mktsel": mk, "searchText": "", "locale": "ko_KR"}, ref)
                rows = json.loads(t).get("block1", [])
            except Exception as ex:
                log.append("%s %s err %s" % (bld.split("/")[-1], mk, str(ex)[:80]))
                break
            hit = [r for r in rows if "변동성" in r.get("codeName", "") or "VKOSPI" in r.get("codeName", "").upper()]
            if rows and not hit and mk in ("", "1"):
                log.append("%s mk=%s rows=%d sample=%s" % (bld.split("/")[-1], mk, len(rows), [r.get("codeName") for r in rows[:6]]))
            if hit:
                code, fb = hit[0], bld
                log.append("FOUND %s mk=%s %s" % (bld.split("/")[-1], mk, hit[:2]))
                break
        if code:
            break
    if not code:
        return None
    fi = fb.split("/")[-1]
    base = {"locale": "ko_KR", "strtDd": s, "endDd": e, "share": "2", "money": "3", "csvxls_isNo": "false",
            "tboxindIdx_%s0_0" % fi: code.get("codeName", ""), "codeNmindIdx_%s0_0" % fi: code.get("codeName", ""),
            "indIdx": code.get("full_code", ""), "indIdx2": code.get("short_code", ""),
            "tboxidxCd_%s0_0" % fi: code.get("codeName", ""), "idxCd": code.get("full_code", ""), "idxCd2": code.get("short_code", "")}
    for hb in ["MDCSTAT01301", "MDCSTAT01201", "MDCSTAT01102", "MDCSTAT00301", "MDCSTAT01001", "MDCSTAT01401"]:
        try:
            t = req(api, dict(base, bld="dbms/MDC/STAT/standard/" + hb), ref)
            j = json.loads(t)
        except Exception as ex:
            log.append("%s err %s" % (hb, str(ex)[:80]))
            continue
        rows = j.get("output") or j.get("block1") or []
        log.append("%s rows=%d keys=%s first=%s" % (hb, len(rows), list(rows[0].keys())[:8] if rows else None, rows[0] if rows else None))
        out = {}
        for r in rows:
            d = str(r.get("TRD_DD", "")).replace("/", "-")
            v = num(r.get("CLSPRC_IDX") or r.get("TDD_CLSPRC"))
            if len(d) == 10 and v:
                out[d] = v
        if len(out) > 5:
            return out
    return None


def investing():
    t = req("https://kr.investing.com/indices/kospi-volatility")
    m = re.search(r'data-test="instrument-price-last"[^>]*>([\d,\.]+)<', t)
    tm = re.search(r'data-test="trading-time-label"[^>]*>.*?<time[^>]*dateTime="([^"]+)"', t, re.S) or re.search(r'<time[^>]*dateTime="([^"]+)"', t)
    log.append("investing price=%s time=%s" % (m and m.group(1), tm and tm.group(1)))
    if not m:
        return None
    d = datetime.now(KST)
    if tm:
        try:
            d = datetime.fromisoformat(tm.group(1).replace("Z", "+00:00")).astimezone(KST)
        except Exception:
            pass
    return {d.strftime("%Y-%m-%d"): num(m.group(1))}


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "vkospi.json"
    try:
        old = json.load(open(path, encoding="utf-8"))
    except Exception:
        old = {}
    hist = {h["date"]: h["value"] for h in old.get("history", [])}
    src = None
    for name, fn in (("KRX 정보데이터시스템", krx), ("investing.com", investing)):
        try:
            got = fn()
        except Exception as e:
            log.append("%s err %s" % (name, str(e)[:200]))
            got = None
        if got:
            hist.update(got)
            src = name
            break
    if not hist:
        json.dump({"error": "no data", "log": log}, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("\n".join(log))
        sys.exit(0)
    days = sorted(hist)[-300:]
    last, prev = days[-1], (days[-2] if len(days) > 1 else None)
    data = {
        "source": src or old.get("source"),
        "date": last, "label": last[5:].replace("-", "/"), "value": round(hist[last], 2),
        "prev": round(hist[prev], 2) if prev else None,
        "change_pct": round((hist[last] / hist[prev] - 1) * 100, 2) if prev else None,
        "history": [{"date": d, "value": round(hist[d], 2)} for d in days],
        "fetched": datetime.now(KST).strftime("%Y-%m-%dT%H:%M+09:00"),
        "log": log[-12:],
    }
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n".join(log)); print("저장:", data["date"], data["value"], data["source"], len(days))


if __name__ == "__main__":
    main()
