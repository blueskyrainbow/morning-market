import urllib.request,json,sys
B="https://ecos.bok.or.kr/api/"
def g(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(B+u,headers={"User-Agent":"Mozilla/5.0"}),timeout=60).read().decode()
        print("GET",u,"->",r[:1500]);print()
    except Exception as e: print("ERR",u,e)
g("StatisticItemList/sample/json/kr/1/30/521Y001/")
g("StatisticSearch/sample/json/kr/1/10/521Y001/D/20261201/20261214/")
g("StatisticSearch/sample/json/kr/11/20/521Y001/D/20261101/20261214/A001")
g("StatisticSearch/sample/json/kr/1/10/521Y001/M/202601/202611/")
g("StatisticSearch/sample/json/kr/1/10/521Y001/W/20261101/20261214/")
g("StatisticTableList/sample/json/kr/1/10/521Y001")
g("StatisticWord/sample/json/kr/1/5/뉴스심리지수")
