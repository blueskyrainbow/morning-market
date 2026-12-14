#!/usr/bin/env python3
"""한국은행 뉴스심리지수(NSI, ECOS 523Y001 일별 A001) → nsi.json (일별 + 월~일 주간 평균). 시험용 sample 키는 한 번에 10건만 주므로 10일 창으로 나눠 읽는다."""
import json,os,sys,time,urllib.request,datetime as dt
OUT="nsi.json";B="https://ecos.bok.or.kr/api/StatisticSearch/sample/json/kr/1/10/523Y001/D/"
KEEP=800
def get(a,b):
    for k in range(3):
        try:
            r=urllib.request.urlopen(urllib.request.Request(B+a+"/"+b+"/A001",headers={"User-Agent":"Mozilla/5.0"}),timeout=60).read().decode("utf-8")
            j=json.loads(r);t=j.get("StatisticSearch")
            return t["row"] if t else []
        except Exception as e:
            print("retry",a,b,e);time.sleep(2)
    return None
old={}
if os.path.exists(OUT):
    try: old=json.load(open(OUT,encoding="utf-8"))
    except Exception: old={}
daily=dict(old.get("daily",{}))
today=dt.date.today()
start=today-dt.timedelta(days=735)
if daily and "--backfill" not in sys.argv:
    last=max(daily);start=max(start,dt.date.fromisoformat(last)-dt.timedelta(days=21))
errs=[];d=start;n=0
while d<=today:
    e=min(d+dt.timedelta(days=9),today)
    rows=get(d.strftime("%Y%m%d"),e.strftime("%Y%m%d"))
    if rows is None: errs.append(d.isoformat())
    else:
        for r in rows:
            t=r["TIME"];v=float(r["DATA_VALUE"])
            daily[f"{t[:4]}-{t[4:6]}-{t[6:]}"]=round(v,2);n+=1
    d=e+dt.timedelta(days=1);time.sleep(0.25)
ks=sorted(daily)[-KEEP:];daily={k:daily[k] for k in ks}
wk={}
for k,v in daily.items():
    x=dt.date.fromisoformat(k);m=x-dt.timedelta(days=x.weekday())
    wk.setdefault(m.isoformat(),[]).append(v)
weekly=[[m,round(sum(v)/len(v),2),len(v)] for m,v in sorted(wk.items())]
out={"stat":"한국은행 ECOS 523Y001 뉴스심리지수(실험적 통계, A001 일별)","updated":dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).strftime("%Y-%m-%dT%H:%M:%S+09:00"),"last":ks[-1] if ks else None,"daily":daily,"weekly":weekly,"errors":errs}
json.dump(out,open(OUT,"w",encoding="utf-8"),ensure_ascii=False,separators=(",",":"))
print("fetched",n,"rows; daily",len(daily),"weekly",len(weekly),"last",out["last"],"errors",errs)
if not daily: sys.exit(1)
