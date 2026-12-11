import urllib.request, re, json, html
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
def get(u,t=90):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=t); return r.status,r.read().decode('utf-8','replace')
    except Exception as e: return str(e),''
def text(h):
    h=re.sub(r'(?s)<(script|style).*?</\1>','',h); h=re.sub(r'<br\s*/?>',' ',h); h=re.sub(r'</t[dh]>',' | ',h); h=re.sub(r'</tr>','\n',h); h=re.sub(r'<[^>]+>',' ',h); h=html.unescape(h)
    return re.sub(r'[ \t]+',' ',re.sub(r'\n\s*\n+','\n',h))
for ts in ["20251201"]:
    st,t=get("http://web.archive.org/web/%s000000id_/https://www.dramexchange.com/"%ts)
    print("=====",ts,st,len(t),flush=True)
    tx=text(t); i=tx.find('Last Update'); tx=re.sub(r'\s*\n\s*',' ¶ ',tx[i-200:]); tx=re.sub(r'(¶ ?)+','¶ ',tx); print(tx[:9000])
