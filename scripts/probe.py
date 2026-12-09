import re,urllib.request
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36","Accept":"*/*"}
def g(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30); return r.status,r.headers.get('content-type'),r.headers.get('content-disposition'),r.read()
    except Exception as e: return 'ERR',str(e),None,b''
for u in ["https://grannyshots.com/?sdm_process_download=1&download_id=176746","https://grannyshots.com/fundstrat-granny-shots-us-large-cap-etf/grny-holdings/"]:
    s,ct,cd,b=g(u); print('==',u,s,ct,cd,len(b))
    t=b.decode('utf-8','replace')
    print(t[:1500] if not t.startswith('<') else re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',re.sub(r'<script.*?</script>|<style.*?</style>','',t,flags=re.S)))[:2500])
    if b[:2]==b'PK': print('XLSX')
