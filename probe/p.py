import urllib.request,json
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
def g(u):
    return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=25).read().decode('utf8','replace')
Y="https://query1.finance.yahoo.com/v8/finance/chart/%s?range=1y&interval=1d"
for s in ["^GSPC","^ADVN","^DECN","^ADV","^DECL","^NYADV","^NYDEC","ADVN","DECN","^NYAD","C:ISSU","^ADVN.N","^ADD","^SPXADP"]:
    try:
        r=json.loads(g(Y%urllib.request.quote(s)))["chart"]["result"][0];c=[x for x in r["indicators"]["quote"][0]["close"] if x is not None];print(s,len(c),c[-3:],r["meta"].get("longName"),r["meta"].get("regularMarketTime"))
    except Exception as e: print(s,repr(e)[:90])
for u in ["http://unicorn.us.com/advdec/NYSE_advn.csv","http://unicorn.us.com/advdec/NYSE_decln.csv","https://stooq.com/q/d/l/?s=advn.us&i=d","https://stooq.com/q/d/l/?s=^advn&i=d","https://www.wsj.com/market-data/stocks/marketsdiary","https://www.mcoscillator.com/data/osc_data/OSC-DATA.csv","https://www.mcoscillator.com/data/osc_data/OSC-DATA.xls"]:
    try:
        t=g(u);print(u,len(t),repr(t[:200]),repr(t[-200:]))
    except Exception as e: print(u,repr(e)[:120])
try:
    t=g("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv").splitlines();print(len(t))
    sy=[x.split(',')[0].replace('.','-') for x in t[1:21]]
    j=json.loads(g("https://query1.finance.yahoo.com/v7/finance/spark?symbols=%s&range=1y&interval=1d"%','.join(sy)));r=j["spark"]["result"];print(len(r),len(r[0]["response"][0]["timestamp"]),str(r[0])[:300])
except Exception as e: print('spark',repr(e)[:200])
