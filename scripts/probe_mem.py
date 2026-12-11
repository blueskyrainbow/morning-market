import urllib.request, re
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
def get(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40); return r.status,r.read().decode('utf-8','replace')
    except Exception as e: return str(e),''
for l in ["https://www.trendforce.com/pricedetail/dram/dram_spot","https://www.trendforce.com/pricedetail/dram/dram_contract","https://www.trendforce.com/pricedetail/flash/flash_spot"]:
    st,h=get(l); print("=====DETAIL",l,st,len(h),flush=True)
    for kw in ("DDR5 16Gb","Highcharts","echarts","Chart(","chart","categories","history","dayRange","2026-1","2025-1"):
        ix=[m.start() for m in re.finditer(re.escape(kw),h)]
        print("KW",kw,len(ix),flush=True)
        for i in ix[:2]: print("   ..",h[max(0,i-150):i+350].replace('\n',' ').replace('\t',' ')[:500])
    scr=[s for s in re.findall(r'<script[^>]*>(.*?)</script>',h,re.S) if len(s)>400 and ('series' in s or 'chart' in s.lower())]
    print("SCRIPTS",len(scr))
    for s in scr[:3]: print("S>>",s[:1200].replace('\n',' '))
    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>(?:(?!</a>).){0,80}(?:History|history|trend)',h): print("HLINK",m.group(1)[:200])
    for m in list(re.finditer(r'href="([^"]*(?:item|id)=[^"]*)"',h))[:10]: print("ILINK",m.group(1)[:200])
