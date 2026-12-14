import urllib.request, re
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30).read()
for u in ["https://finance.naver.com/sise/sise_quant_high.naver?sosok=0","https://finance.naver.com/sise/sise_group.naver?type=upjong"]:
    b=get(u).decode("euc-kr","ignore")
    i=b.find('class="type_')
    t=re.sub(r"\s+"," ",b[i:i+6000])
    print("==",u,i); print(t[:3500])
