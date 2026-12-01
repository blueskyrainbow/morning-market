import urllib.request, sys
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36","Accept":"*/*"}
URLS=[
"https://m.stock.naver.com/api/index/KOSPI/trend?pageSize=10",
"https://m.stock.naver.com/api/index/KOSPI/investorTrend?pageSize=10",
"https://m.stock.naver.com/api/index/KOSPI/integration",
"https://m.stock.naver.com/api/index/KOSPI/basic",
"https://api.stock.naver.com/index/KOSPI/trend?pageSize=10",
"https://m.stock.naver.com/api/stock/005930/integration",
"https://finance.daum.net/api/investor/days?page=1&perPage=10&market=KOSPI",
"https://arkfunds.io/api/v2/etf/trades?symbol=ARKK&period_start=2026-11-20",
"https://arkfunds.io/api/v2/etf/holdings?symbol=ARKK&date_from=2026-11-24",
"https://www.capitalgroup.com/api/investments/investment-service/v1/etfs/cggr/download/daily-holdings?audience=advisor&redirect=true&date=2026-11-24",
"https://www.ishares.com/us/product-screener/product-screener-v3.1.jsn?dcrPath=/templatedata/config/product-screener-v3/data/en/us-ishares/ishares-product-screener-backend-config&siteEntryPassthrough=true",
]
for u in URLS:
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=25)
        b=r.read()
        try: t=b.decode('utf-8')
        except: t=b.decode('euc-kr','replace')
        print("OK",r.status,len(b),u,"\n   ",t[:300].replace("\n"," | "),flush=True)
    except Exception as e:
        print("ERR",u,e,flush=True)
