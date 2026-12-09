import re,urllib.request
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36","Accept":"*/*"}
def g(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30); return r.status,r.read()
    except Exception as e: return 'ERR',str(e).encode()
for u in ["https://grannyshots.com/fundstrat-granny-shots-us-large-cap-etf/"]:
    s,b=g(u); t=b.decode('utf-8','replace'); print(s,len(t))
    for m in sorted(set(re.findall(r'(?:href|src|data-[a-z-]+)=["\']([^"\']+)["\']',t))):
        if re.search(r'holding|csv|xls|download|sdm|json|api|ajax|\.pdf',m,re.I): print('LINK',m[:220])
    txt=re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',re.sub(r'<script.*?</script>|<style.*?</style>','',t,flags=re.S)))
    i=txt.find('Holdings'); print(txt[i:i+1200])
    for mm in list(re.finditer(r'Shares Held|Shares|Ticker',t))[:6]: print('K::',re.sub(r'\s+',' ',t[max(0,mm.start()-100):mm.start()+200]))
