import re,urllib.request
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36","Accept":"*/*"}
def g(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30); return r.status,r.read()
    except Exception as e: return 'ERR',str(e).encode()
s,b=g("https://www.grannyshots.com/"); t=b.decode('utf-8','replace')
print(s,len(t))
for m in re.findall(r'href=["\']([^"\']+)["\']',t):
    if re.search(r'holding|csv|xls|download|pdf|etf',m,re.I): print('HREF',m[:200])
for kw in ['Shares','shares','CUSIP','as of','As of','holding-title']:
    for mm in list(re.finditer(kw,t))[:2]: print(kw,'::',re.sub(r'\s+',' ',t[max(0,mm.start()-150):mm.start()+250]))
print(re.sub(r'\s+',' ',re.sub(r'<script.*?</script>|<style.*?</style>','',t,flags=re.S))[:200])
txt=re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',re.sub(r'<script.*?</script>|<style.*?</style>','',t,flags=re.S)))
i=txt.find('Holdings'); print(txt[i:i+1500])
