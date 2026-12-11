import urllib.request, re
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
def get(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40); return r.status,r.read().decode('utf-8','replace')
    except Exception as e: return str(e),''
seen=[]
for u in ["https://www.trendforce.com/price/dram/dram_spot","https://www.trendforce.com/price/flash/flash_spot","https://www.trendforce.com/price/flash/flash_contract"]:
    st,h=get(u)
    ls=sorted(set(re.findall(r'https?://www\.trendforce\.com/pricedetail/[^"\'<> ]+',h)))
    print("=====",u,st,len(ls),flush=True)
    for l in ls: print("PD",l)
    seen+=ls
u=[l for l in seen if 'dram_spot' in l or 'ddr5' in l.lower()]
print("TRY",u[:3])
for l in (u[:1] or seen[:1]):
    st,h=get(l); print("=====DETAIL",l,st,len(h))
    for m in re.finditer(r'(?i)(chart|series|data\s*[:=]|dataset|json|ajax|api/)[^\n]{0,200}',h): print("D",m.group(0)[:260])
    i=h.find('<table'); print(h[i:i+1500].replace('\n',' '))
