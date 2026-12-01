import urllib.request, sys, os
sys.path.insert(0,os.path.dirname(__file__))
import xlsx_mini
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36","Accept":"*/*"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40).read()
base="https://www.capitalgroup.com/api/investments/investment-service/v1/etfs/cggr/download/daily-holdings?audience=advisor&redirect=true"
for q in ["","&date=2026-11-20","&asOfDate=2026-11-20","&effectiveDate=2026-11-20","&date=11/20/2026","&asOfDate=20261120"]:
    try:
        rs=xlsx_mini.rows(get(base+q),1);print("CG",q,rs[0][-1],len(rs),flush=True)
    except Exception as e: print("CGERR",q,e)
for u in ["https://am.jpmorgan.com/FundsMarketingHandler/excel?type=dailyETFHoldings&cusip=46654Q203&country=us&role=adv&fundType=N_ETF&locale=en-US&isUnderlyingHolding=false&isProxyHolding=false",
          "https://am.jpmorgan.com/us/en/asset-management/adv/products/jpmorgan-nasdaq-equity-premium-income-etf-etf-shares-46654q203.md",
          "https://am.jpmorgan.com/FundsMarketingHandler/product-data?cusip=46654Q203&country=us&role=adv&language=en&userLoggedIn=false&version=8.21_1"]:
    try:
        b=get(u);print("JPM",len(b),u,"\n  ",b[:1500],flush=True)
        if b[:2]==b"PK":
            rs=xlsx_mini.rows(b,0);print("  rows",len(rs));[print("   ",r[:8]) for r in rs[:8]]
    except Exception as e: print("JPMERR",u,e)
