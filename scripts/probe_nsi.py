import urllib.request,json,time
B="https://ecos.bok.or.kr/api/"
def get(u):
    r=urllib.request.urlopen(urllib.request.Request(B+u,headers={"User-Agent":"Mozilla/5.0"}),timeout=60).read().decode("utf-8")
    return json.loads(r)
hits=[];tot=None;n=0
for s in range(1,6000,10):
    try:
        j=get(f"StatisticTableList/sample/json/kr/{s}/{s+9}/")
    except Exception as e:
        print("ERR",s,e);break
    t=j.get("StatisticTableList")
    if not t:
        print("END",s,json.dumps(j,ensure_ascii=False)[:300]);break
    tot=t.get("list_total_count")
    for r in t["row"]:
        n+=1
        nm=r.get("STAT_NAME","")
        if "뉴스" in nm or "심리" in nm or "NSI" in nm: hits.append(r)
    time.sleep(0.15)
print("total",tot,"read",n)
for r in hits: print(json.dumps(r,ensure_ascii=False))
