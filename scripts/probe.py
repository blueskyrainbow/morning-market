import urllib.request, re, sys, os, io, zipfile
sys.path.insert(0,os.path.dirname(__file__))
import xlsx_mini
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36","Accept":"*/*"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40).read()
b=get("https://www.capitalgroup.com/api/investments/investment-service/v1/etfs/cggr/download/daily-holdings?audience=advisor&redirect=true")
z=zipfile.ZipFile(io.BytesIO(b));print([n for n in z.namelist() if 'sheet' in n])
for i in range(3):
    try:
        rs=xlsx_mini.rows(b,i);print("SHEET",i,len(rs))
        for r in rs[:14]: print("   ",[str(x)[:40] if x is not None else None for x in r])
    except Exception as e: print("E",i,e)
h=get("https://www.ishares.com/us/products/307283/ishares-u-s-equity-factor-rotation-active-etf").decode("utf-8","replace")
for m in list(re.finditer(r'fileType=csv',h))[:4]: print("CTX",h[max(0,m.start()-250):m.start()+120].replace("\n"," "))
for m in list(re.finditer(r'\.ajax',h))[:6]: print("AJ",h[max(0,m.start()-120):m.start()+60].replace("\n"," "))
