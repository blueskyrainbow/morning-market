import urllib.request, re, json
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
def get(u,t=60):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=t); return r.status,r.read().decode('utf-8','replace')
    except Exception as e: return str(e),''
for url in ["trendforce.com/price/dram/dram_spot","trendforce.com/price/flash/flash_spot","trendforce.com/price/flash/flash_contract","trendforce.com/price/dram/dram_contract","dramexchange.com/Price/Dram_Spot"]:
    u="http://web.archive.org/cdx/search/cdx?url=%s&from=20241201&output=json&fl=timestamp,statuscode&filter=statuscode:200&collapse=timestamp:8"%url
    st,t=get(u,90); 
    try: j=json.loads(t); print("CDX",url,st,len(j)-1,j[1:3],j[-2:],flush=True)
    except Exception as e: print("CDX",url,st,t[:200],flush=True)
# one archived snapshot
st,t=get("http://web.archive.org/web/20250630000000id_/https://www.trendforce.com/price/dram/dram_spot",90)
print("SNAP",st,len(t)); i=t.find('DDR5 16Gb'); print(t[max(0,i-600):i+1800].replace('\n',' ')[:2400])
