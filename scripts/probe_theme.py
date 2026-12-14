import urllib.request, json, re
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30).read()
for u in ["https://finance.naver.com/sise/sise_quant_high.naver?sosok=0","https://finance.naver.com/sise/sise_group.naver?type=upjong"]:
    try:
        b=get(u).decode("euc-kr","ignore")
        i=b.find("<table")
        print("==",u,len(b)); print(re.sub(r"\s+"," ",b[i:i+3500]))
    except Exception as e: print("FAIL",u,e)
for s in ["^GSPC","^KS11","005930.KS","454910.KS","277810.KQ","053800.KQ","VRT","XLK","RKLB","IONQ"]:
    try:
        j=json.loads(get(f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?range=1y&interval=1d"))
        r=j["chart"]["result"][0];q=r["indicators"]["quote"][0]
        print(s,len(r["timestamp"]),q["close"][-1],q["volume"][-1],r["meta"].get("exchangeTimezoneName"))
    except Exception as e: print("YF FAIL",s,e)
