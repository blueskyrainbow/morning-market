import urllib.request, json, re, io, zipfile
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36","Accept":"*/*"}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40).read()
import subprocess,sys
subprocess.run([sys.executable,"-m","pip","install","-q","openpyxl"])
import openpyxl
for t in ["cggr","cgdv","cgus","cggo","cgdg"]:
    try:
        b=get("https://www.capitalgroup.com/api/investments/investment-service/v1/etfs/%s/download/daily-holdings?audience=advisor&redirect=true"%t)
        wb=openpyxl.load_workbook(io.BytesIO(b),read_only=True,data_only=True)
        ws=wb.worksheets[0];rows=list(ws.iter_rows(values_only=True))
        print("CG",t,len(rows),wb.sheetnames)
        for r in rows[:12]: print("   ",r)
    except Exception as e: print("CGERR",t,e)
for pid,slug,tk in [(331795,"ishares-large-cap-value-active-etf","BLCV"),(307283,"ishares-u-s-equity-factor-rotation-active-etf","DYNF"),(339081,"ishares-a-i-innovation-and-tech-active-etf","BAI")]:
    try:
        h=get("https://www.ishares.com/us/products/%d/%s"%(pid,slug)).decode("utf-8","replace")
        ls=sorted(set(re.findall(r'(/us/products/[^"\']+?\.ajax\?fileType=csv[^"\']*)',h)))
        print("ISH",tk,ls[:5])
        for l in ls[:2]:
            c=get("https://www.ishares.com"+l.replace("&amp;","&")).decode("utf-8-sig","replace")
            print("   CSV",l,"\n",c[:1200])
    except Exception as e: print("ISHERR",tk,e)
