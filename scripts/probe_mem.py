import urllib.request, re, sys
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
def get(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40); return r.status,r.read().decode('utf-8','replace')
    except Exception as e: return str(e),''
for u in ["https://www.trendforce.com/price/dram/dram_spot","https://www.trendforce.com/price/flash/flash_spot","https://www.dramexchange.com/"]:
    st,h=get(u); print("=====",u,st,len(h),flush=True)
    for m in re.finditer(r'(?i)(href|data-[a-z-]+|src)="([^"]*(history|chart|trend|api|json)[^"]*)"',h):
        print("LINK",m.group(2)[:200])
    for m in list(re.finditer(r'(?i)<script[^>]*>([^<]{0,300})',h))[:0]: print(m.group(1))
    i=h.find('DDR5 16Gb'); print(h[max(0,i-300):i+900].replace('\n',' ')[:1400])
