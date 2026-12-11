import urllib.request, re, json
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
def get(u,t=90):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=t); return r.status,r.read().decode('utf-8','replace')
    except Exception as e: return str(e),''
def cdx(url,extra=""):
    u="http://web.archive.org/cdx/search/cdx?url=%s&from=20241201&output=json&fl=timestamp,original,statuscode&filter=statuscode:200&collapse=timestamp:8%s"%(url,extra)
    st,t=get(u)
    try: return json.loads(t)[1:]
    except Exception: return []
for url,ex in [("dramexchange.com/",""),("www.dramexchange.com/",""),("dramexchange.com/Price/*","&matchType=prefix"),("www.dramexchange.com/Price/*","&matchType=prefix"),("trendforce.com/price/*","&matchType=prefix")]:
    r=cdx(url,"" if not ex else ex)
    from collections import Counter
    c=Counter(x[1].split('?')[0][:80] for x in r)
    print("CDX",url,len(r),c.most_common(8),flush=True)
    if r: print("   first/last",r[0][:2],r[-1][:2])
