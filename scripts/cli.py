"""OECD 경기선행지수 순환변동치(CLI, 진폭조정)를 FRED(KORLOLITOAASTSAM·USALOLITOAASTSAM)에서 받아 cli.json으로 저장.
OECD가 매월 10일 안팎에 새 달 값을 내므로 매월 12일(과 13일 재시도)에 GitHub Actions로 실행. 표준 라이브러리만 사용."""
import csv, io, json, sys, time, urllib.request
from datetime import datetime, timezone, timedelta

KST = timezone(timedelta(hours=9))
SER = {"kr": "KORLOLITOAASTSAM", "us": "USALOLITOAASTSAM"}
UA = {"User-Agent": "Mozilla/5.0 (compatible; ih-market-compass)"}


def fred(sid):
    url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=%s&cosd=2024-01-01" % sid
    req = urllib.request.Request(url, headers=UA)
    text = None
    for i in range(5):  # FRED가 가끔 느려 재시도
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                text = r.read().decode("utf-8")
            break
        except Exception as e:
            print("재시도", sid, i + 1, repr(e)[:80])
            time.sleep(5 * (i + 1))
    if text is None:
        raise RuntimeError("FRED 응답 없음: " + sid)
    out = {}
    for row in csv.reader(io.StringIO(text)):
        if len(row) < 2 or not row[0][:2] == "20":
            continue
        try:
            out[row[0][:7]] = round(float(row[1]), 3)
        except ValueError:
            continue
    return out


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "cli.json"
    data = {k: fred(s) for k, s in SER.items()}
    if not data["kr"] or not data["us"]:
        print("FRED 값 없음"); sys.exit(1)
    last = max(set(data["kr"]) | set(data["us"]))
    months = sorted(set(data["kr"]) | set(data["us"]))[-26:]
    out = {
        "source": "FRED KORLOLITOAASTSAM·USALOLITOAASTSAM (OECD CLI 진폭조정)",
        "latest": last,
        "latest_kr": max(data["kr"]), "latest_us": max(data["us"]),
        "months": months,
        "kr": [data["kr"].get(m) for m in months],
        "us": [data["us"].get(m) for m in months],
        "fetched": datetime.now(KST).strftime("%Y-%m-%dT%H:%M+09:00"),
    }
    try:
        old = json.load(open(path, encoding="utf-8"))
        if {k: v for k, v in old.items() if k != "fetched"} == {k: v for k, v in out.items() if k != "fetched"}:
            print("변화 없음", last); return
    except Exception:
        pass
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("저장:", last, out["kr"][-1], out["us"][-1])


if __name__ == "__main__":
    main()
