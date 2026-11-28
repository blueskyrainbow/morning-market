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


def last_bdays(n):
    d, out = datetime.now(KST), []
    if d.hour < 16:
        d -= timedelta(days=1)
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.strftime("%Y%m%d"))
        d -= timedelta(days=1)
    return out


def find_row(rows):
    for r in rows:
        nm = str(r.get("IDX_NM", "")) + str(r.get("IDX_IND_NM", ""))
        if "변동성" in nm or "VKOSPI" in nm.upper():
            return r
    return None


def krx():
    ref = "https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201030101"
    try:
        req(ref)
    except Exception as e:
        log.append("krx loader: %s" % e)
    api = "https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd"
    days = last_bdays(4)
    combos = []
    for hb in ["MDCSTAT01201", "MDCSTAT01001", "MDCSTAT01101", "MDCSTAT01301"]:
        combos.append((hb, {}))
    for mid in ["01", "02", "03", "04", "05", "06", "07", "08"]:
        combos.append(("MDCSTAT00101", {"idxIndMidclssCd": mid}))
    found = None
    for hb, extra in combos:
        for dd in days[:2]:
            try:
                t = req(api, dict({"bld": "dbms/MDC/STAT/standard/" + hb, "locale": "ko_KR", "trdDd": dd, "share": "2", "money": "3", "csvxls_isNo": "false"}, **extra), ref)
                j = json.loads(t)
            except Exception as ex:
                log.append("%s %s err %s" % (hb, extra, str(ex)[:60]))
                break
            rows = j.get("output") or j.get("OutBlock_1") or j.get("block1") or []
            if not rows:
                continue
            r = find_row(rows)
            log.append("%s %s %s rows=%d names=%s%s" % (hb, extra, dd, len(rows), [x.get("IDX_NM") for x in rows[:4]], " HIT" if r else ""))
            if r:
                found = (hb, extra, r)
            break
        if found:
            break
    if not found:
        return None
    hb, extra, r = found
    log.append("row=%s" % r)
    out = {}
    for dd in days:
        try:
            t = req(api, dict({"bld": "dbms/MDC/STAT/standard/" + hb, "locale": "ko_KR", "trdDd": dd, "share": "2", "money": "3", "csvxls_isNo": "false"}, **extra), ref)
            rr = find_row(json.loads(t).get("output") or [])
            v = rr and num(rr.get("CLSPRC_IDX"))
            if v:
                out["%s-%s-%s" % (dd[:4], dd[4:6], dd[6:])] = v
        except Exception:
            pass
    return out or None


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
