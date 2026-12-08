import json, re, urllib.request, time
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
def g(u,h=None,n=1500,enc=None):
    hh=dict(UA);hh.update(h or {})
    try:
        b=urllib.request.urlopen(urllib.request.Request(u,headers=hh),timeout=30).read()
        try:t=b.decode(enc or 'utf-8')
        except Exception:t=b.decode('euc-kr','replace')
        print('OK',u,len(t));print(t[:n].replace('\n',' '));return t
    except Exception as e:
        print('ERR',u,repr(e)[:150])
D={"Referer":"https://finance.daum.net/"}
t=g("https://finance.daum.net/api/market_index/days?page=1&perPage=2&market=KOSPI&pagination=true",D,1800)
t=g("https://finance.naver.com/sise/sise_deposit.naver?&page=1",None,100)
if t:
    i=t.find('고객예탁금');print(re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',t[i:i+6000]))[:1800])
for u in ["https://m.stock.naver.com/api/index/KPI200/trend?bizdate=20261208","https://m.stock.naver.com/api/index/KOSPI/trend?bizdate=20261208","https://finance.naver.com/sise/futures.naver","https://finance.naver.com/sise/sise_index_day.naver?code=KPI200","https://finance.naver.com/sise/investorDealTrendDay.naver?bizdate=20261208&sosok=01"]:
    t=g(u,{"Referer":"https://m.stock.naver.com/"},600)
    if t and 'finance.naver.com' in u:
        for m in re.finditer(r'외국인',t):
            print('  ctx',re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',t[m.start()-200:m.start()+400]))[:400]);break
g("https://query1.finance.yahoo.com/v8/finance/chart/KRW%3DX?range=5d&interval=1d",None,300)
g("https://fchart.stock.naver.com/sise.nhn?symbol=114260&timeframe=day&count=3&requestType=0",None,500)
g("https://m.stock.naver.com/api/stocks/marketValue/KOSDAQ?page=1&pageSize=3",None,600)
g("https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2&cosd=2026-11-25",None,400)
