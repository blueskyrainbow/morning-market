import urllib.request, json, time
def get(stat, item, a, b):
    u="https://ecos.bok.or.kr/api/StatisticSearch/sample/json/kr/1/10/%s/M/%s/%s/%s"%(stat,a,b,item)
    j=json.loads(urllib.request.urlopen(u,timeout=30).read().decode())
    return j.get("StatisticSearch",{}).get("row",[])
months=[]
y,m=2024,1
while (y,m)<=(2026,10):
    months.append("%d%02d"%(y,m)); m+=1
    if m>12: y,m=y+1,1
out={}
for stat,item in [("901Y067","I16D"),("901Y067","I16E"),("901Y033","A00"),("901Y033","AB00")]:
    vals={}
    for i in range(0,len(months),10):
        rows=get(stat,item,months[i],months[min(i+9,len(months)-1)])
        for r in rows: vals[r["TIME"]]=(r["DATA_VALUE"],r.get("ITEM_NAME1"),r.get("ITEM_NAME2"),r.get("UNIT_NAME"))
        time.sleep(0.3)
    out[stat+"/"+item]=vals
    print(stat,item,len(vals),list(vals.items())[:2],list(vals.items())[-2:],flush=True)
print("JSON",json.dumps({k:{t:v[0] for t,v in d.items()} for k,d in out.items()}))
