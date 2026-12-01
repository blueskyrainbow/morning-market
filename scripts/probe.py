import urllib.request, json, re
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36","Accept":"*/*"}
def g(u,n=400):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30);b=r.read()
        t=b.decode('utf-8','replace');print("OK",len(b),u,"\n   ",t[:n].replace("\n"," | "),flush=True);return t
    except Exception as e: print("ERR",u,e,flush=True)
for u in ["https://m.stock.naver.com/api/index/KOSPI/trend?bizdate=20261127",
          "https://m.stock.naver.com/api/index/KOSPI/trend?page=1&pageSize=10&bizdate=20261201",
          "https://m.stock.naver.com/api/index/KOSPI/trend?startIdx=0&pageSize=10",
          "https://m.stock.naver.com/api/index/KOSDAQ/trend",
          "https://m.stock.naver.com/api/index/KOSPI/investor/trend?pageSize=10",
          "https://m.stock.naver.com/api/index/KOSPI/price?pageSize=5&page=1",
          "https://m.stock.naver.com/api/stock/005930/trend?pageSize=10&bizdate=20261120"]:
    g(u,500)
t=g("https://www.ishares.com/us/product-screener/product-screener-v3.1.jsn?dcrPath=/templatedata/config/product-screener-v3/data/en/us-ishares/ishares-product-screener-backend-config&siteEntryPassthrough=true",10)
if t:
    d=json.loads(t)
    for k,v in d.items():
        tk=v.get("localExchangeTicker")
        if tk in ("BAI","DYNF","BLCV"):
            print("ISH",tk,k,v.get("productPageUrl"),v.get("fundName"))
            url="https://www.ishares.com"+v.get("productPageUrl")+"/1467271812596.ajax?fileType=csv&fileName=%s_holdings&dataType=fund"%tk
            g(url,900)
