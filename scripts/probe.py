import urllib.request, sys
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36","Accept":"*/*"}
URLS=[
"https://finance.naver.com/sise/investorDealTrendDay.naver?bizdate=20261201&sosok=01",
"https://finance.naver.com/sise/investorDealTrendDay.naver?bizdate=20261201&sosok=02",
"https://m.stock.naver.com/api/stock/005930/trend?pageSize=10",
"https://m.stock.naver.com/api/stocks/marketValue/KOSPI?page=1&pageSize=5",
"https://m.stock.naver.com/api/stocks/marketValue/KOSDAQ?page=1&pageSize=5",
"https://finance.naver.com/item/frgn.naver?code=005930",
"https://finance.naver.com/sise/sise_deal_rank_iframe.naver?sosok=01&investor_gubun=9000&type=buy",
"https://finance.naver.com/sise/sise_deal_rank_iframe.naver?sosok=01&investor_gubun=1000&type=sell",
"https://assets.ark-funds.com/fund-documents/funds-etf-csv/ARK_INNOVATION_ETF_ARKK_HOLDINGS.csv",
"https://ark-funds.com/wp-content/uploads/funds-etf-csv/ARK_INNOVATION_ETF_ARKK_HOLDINGS.csv",
"https://www.capitalgroup.com/api/investments/investment-service/v1/etfs/cggr/download/daily-holdings?audience=advisor&redirect=true",
"https://www.ishares.com/us/products/etf-investments",
"https://am.jpmorgan.com/us/en/asset-management/adv/products/jpmorgan-active-growth-etf-etf-shares-46654q823",
"https://www.troweprice.com/financial-intermediary/us/en/investments/etfs/capital-appreciation-equity-etf.html",
"https://www.alger.com/Pages/FundDetails.aspx?FundId=ATFV",
"https://www.zacks.com/funds/etf/CGGR/holding",
"https://stockanalysis.com/etf/cggr/holdings/",
"https://www.etf.com/CGGR",
"https://query1.finance.yahoo.com/v10/finance/quoteSummary/CGGR?modules=topHoldings",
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
