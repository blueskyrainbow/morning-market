import re,urllib.request,sys
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36","Accept":"*/*"}
def g(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30)
        b=r.read(); return r.status,r.headers.get('content-type'),b
    except Exception as e:
        return 'ERR',str(e)[:150],b''
urls=["https://www.avantisinvestors.com/avantis-investments/avantis-us-equity-etf/",
"https://www.avantisinvestors.com/avantis-investments/etf-holdings/",
"https://www.avantisinvestors.com/content/dam/ai/holdings/AVUS.csv",
"https://www.fundstratetfs.com/",
"https://fundstrat.com/granny-shots/",
"https://fundstrat.com/etfs/",
"https://stockanalysis.com/etf/grny/holdings/",
"https://stockanalysis.com/etf/avus/holdings/",
"https://www.toroso.com/funds/",
"https://etfs.fundstrat.com/grny",
"https://www.ssga.com/",
]
for u in urls:
    s,ct,b=g(u); print('==',u,s,ct,len(b),flush=True)
    t=b.decode('utf-8','replace')
    for m in sorted(set(re.findall(r'["\'(]([^"\'()\s]*(?:holding|\.csv|\.xlsx?|download)[^"\'()\s]*)',t,re.I)))[:25]: print('   ',m[:200])
    if 'stockanalysis' in u: print(re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',t))[:1200])
