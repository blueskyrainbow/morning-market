import urllib.request, urllib.parse, http.cookiejar
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
cj=http.cookiejar.CookieJar();op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
def req(u,data=None,ref=None):
    h={"User-Agent":UA,"Referer":ref or "https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201020301"}
    if data:h["Content-Type"]="application/x-www-form-urlencoded; charset=UTF-8";h["X-Requested-With"]="XMLHttpRequest"
    try:
        r=op.open(urllib.request.Request(u,data=data and urllib.parse.urlencode(data).encode(),headers=h),timeout=30);t=r.read().decode('utf-8','replace');print('OK',u,r.status,len(t));print(t[:500].replace('\n',' '))
    except Exception as e:print('ERR',u,repr(e)[:200])
req("https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201020301")
for bld in ["dbms/MDC/STAT/standard/MDCSTAT13102","dbms/MDC/STAT/standard/MDCSTAT13101","dbms/MDC/STAT/standard/MDCSTAT13103","dbms/MDC/STAT/standard/MDCSTAT12602"]:
    for extra in [{"strtDd":"20261201","endDd":"20261208","prodId":"KRDRVFUK2I","invstTpCd":"9000","share":"1","money":"1"}]:
        d={"bld":bld,"locale":"ko_KR","csvxls_isNo":"false"};d.update(extra)
        req("https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd",d)
