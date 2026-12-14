import urllib.request,json
B="https://ecos.bok.or.kr/api/"
def g(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(B+u,headers={"User-Agent":"Mozilla/5.0"}),timeout=60).read().decode()
        print("GET",u,"->",r[:2500]);print()
    except Exception as e: print("ERR",u,e)
g("StatisticItemList/sample/json/kr/1/10/523Y001/")
g("StatisticTableList/sample/json/kr/1/10/523Y001")
for a,b in (("20261201","20261214"),("20261101","20261130"),("20260801","20260831"),("20260901","20260915"),("20260101","20260110")):
    g(f"StatisticSearch/sample/json/kr/1/10/523Y001/D/{a}/{b}/")
