import json, re, urllib.request
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
def g(u,h=None):
    hh=dict(UA);hh.update(h or {})
    try:
        b=urllib.request.urlopen(urllib.request.Request(u,headers=hh),timeout=40).read()
        try:t=b.decode('utf-8')
        except Exception:t=b.decode('euc-kr','replace')
        print('OK',u,len(t));return t
    except Exception as e:
        print('ERR',u,repr(e)[:120])
t=g("https://finance.naver.com/sise/sise_deposit.naver?&page=1")
if t:
    i=t.find('<tbody');print(re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',t[i:i+4000]))[:900]) if i>=0 else print('no tbody', re.findall(r'class="[^"]*type[^"]*"',t)[:5]); 
    for m in re.finditer(r'2026\.1[0-2]\.\d\d',t):
        print('  date ctx',re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',t[m.start()-50:m.start()+500]))[:300]);break
M={"Referer":"https://m.stock.naver.com/"}
for u in ["https://m.stock.naver.com/api/index/FUT/price?pageSize=3&page=1","https://m.stock.naver.com/api/futures/KOSPI200/trend","https://m.stock.naver.com/api/index/KPI200/price?pageSize=2&page=1","https://api.stock.naver.com/index/KOSPI/deposit","https://m.stock.naver.com/api/index/KOSPI/deposit?pageSize=3&page=1","https://finance.daum.net/api/market_index/days?page=1&perPage=1&market=KOSPI200&pagination=true","https://finance.daum.net/api/investor/days?page=1&perPage=3&market=KOSPI&pagination=true"]:
    t=g(u,M if 'naver' in u else {"Referer":"https://finance.daum.net/"})
    if t:print(t[:350].replace('\n',' '))
t=g("https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2&cosd=2026-11-25")
