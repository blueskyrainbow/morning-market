import urllib.request, sys, os
sys.path.insert(0,os.path.dirname(__file__))
import xlsx_mini
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36","Accept":"*/*"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40).read()
b="https://am.jpmorgan.com/FundsMarketingHandler/excel?type=dailyETFHoldings&cusip=46654Q609&country=us&role=adv&fundType=N_ETF&locale=en-US&isUnderlyingHolding=false&isProxyHolding=false"
for q in ["","&date=2026-11-20","&asOfDate=2026-11-20","&effectiveDate=2026-11-20","&holdingDate=2026-11-20","&date=20261120"]:
    try:
        rs=xlsx_mini.rows(get(b+q),0);print("JPM",q,rs[0][-1],len(rs),rs[2][:6],flush=True)
    except Exception as e: print("ERR",q,e)
