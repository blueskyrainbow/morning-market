import urllib.request, json
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept":"application/json","Referer":"https://m.stock.naver.com/"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30).read().decode("utf-8","ignore")
for p in ["stocks/quantHigh/KOSPI?page=1&pageSize=10","stocks/quantHigh/KOSDAQ?page=1&pageSize=10","stocks/volumeRise/KOSPI?page=1&pageSize=10","stocks/up/KOSPI?page=1&pageSize=5","stocks/industry?page=1&pageSize=100","stocks/industry/KOSPI","domestic/stock/industry?page=1&pageSize=100"]:
    try:
        t=get("https://m.stock.naver.com/api/"+p); print("OK",p,len(t),t[:700])
    except Exception as e: print("FAIL",p,e)
