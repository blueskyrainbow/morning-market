"""VKOSPI(코스피200 변동성지수) 일별 종가를 vkospi.json 기록에 이어 붙인다.
한국거래소 KRX Open API(https://openapi.krx.co.kr, 파생상품지수 일별시세) 인증키가 저장소 비밀값
KRX_API_KEY 로 등록돼 있을 때만 동작하고, 없으면 기존 파일을 그대로 둔다.
(키가 없을 때는 아침 7:30·오후 5시 갱신 작업이 공식 종가를 확인해 이 파일에 이어 붙인다.)"""
import json, os, sys, urllib.request
from datetime import datetime, timezone, timedelta

KST = timezone(timedelta(hours=9))
API = "https://data-dbg.krx.co.kr/svc/apis/idx/drvprod_dd_trd?basDd=%s"


def fetch(key, ymd):
    r = urllib.request.Request(API % ymd, headers={"AUTH_KEY": key, "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(r, timeout=30) as f:
        rows = json.loads(f.read().decode("utf-8")).get("OutBlock_1", [])
    for x in rows:
        nm = str(x.get("IDX_NM", ""))
        if "변동성" in nm or "VKOSPI" in nm.upper():
            return float(str(x.get("CLSPRC_IDX", "")).replace(",", ""))
    return None


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "vkospi.json"
    key = os.environ.get("KRX_API_KEY", "").strip()
    if not key:
        print("KRX_API_KEY 없음: 건너뜀"); return
    d = json.load(open(path, encoding="utf-8"))
    hist = {h["date"]: h["value"] for h in d.get("history", [])}
    day, added = datetime.now(KST), 0
    for _ in range(10):
        if day.weekday() < 5:
            iso = day.strftime("%Y-%m-%d")
            if iso not in hist:
                try:
                    v = fetch(key, day.strftime("%Y%m%d"))
                except Exception as e:
                    print("err", iso, e); v = None
                if v:
                    hist[iso] = round(v, 2); added += 1
        day -= timedelta(days=1)
    if not added:
        print("새 값 없음"); return
    days = sorted(hist)[-300:]
    last, prev = days[-1], days[-2]
    d.update({"source": "KRX Open API", "date": last, "label": last[5:].replace("-", "/"), "value": hist[last], "prev": hist[prev],
              "change_pct": round((hist[last] / hist[prev] - 1) * 100, 2), "history": [{"date": x, "value": hist[x]} for x in days],
              "fetched": datetime.now(KST).strftime("%Y-%m-%dT%H:%M+09:00")})
    json.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("추가", added, last, hist[last])


if __name__ == "__main__":
    main()
