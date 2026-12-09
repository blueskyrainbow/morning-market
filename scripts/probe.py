import re,urllib.request,sys,json
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36","Accept":"*/*"}
def g(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30)
        return r.status,r.headers.get('content-type'),r.read()
    except Exception as e:
        return 'ERR',str(e)[:150],b''
s,ct,b=g("https://www.avantisinvestors.com/avantis-investments/avantis-us-equity-etf/")
t=b.decode('utf-8','replace')
i=t.find('etfHoldings:[')
print('AV', t[i-300:i+1500])
print('asof', re.findall(r'(?:etfHoldingsAsOfDate|topHoldingsAsOfDate|numberOfHoldings):[^,}]{0,40}',t))
j=t.find('etfHoldings:[{'); k=t.find(']',j); print('len etfHoldings segment',k-j)
s,ct,b=g("https://stockanalysis.com/etf/grny/holdings/"); t=b.decode('utf-8','replace')
i=t.find('holdingsTable:'); print('SA',t[i:i+900]); print(re.findall(r'updated[^,]{0,60}',t)[:5], re.findall(r'[Aa]s of[^<]{0,40}',t)[:3])
for u in ["https://www.grannyshots.com/","https://fundstrat.com/grny/","https://www.fundstrat.com/etfs","https://etfs.fundstrat.com/","https://www.etf.com/GRNY","https://fundstrat.com/","https://tidaletfservices.com/","https://www.toroso.com/","https://stockanalysis.com/api/etf/holdings/grny","https://query1.finance.yahoo.com/v10/finance/quoteSummary/GRNY?modules=topHoldings"]:
    s,ct,b=g(u); t=b.decode('utf-8','replace'); print('==',u,s,ct,len(b))
    for m in sorted(set(re.findall(r'["\'(]([^"\'()\s]*(?:holding|\.csv|\.xlsx?)[^"\'()\s]*)',t,re.I)))[:15]: print('   ',m[:200])
