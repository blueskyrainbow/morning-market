import re,urllib.request
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36","Accept":"*/*"}
r=urllib.request.urlopen(urllib.request.Request("https://grannyshots.com/fundstrat-granny-shots-us-large-cap-etf/grny-holdings/",headers=UA),timeout=30)
t=r.read().decode('utf-8','replace')
i=t.find('<table'); print('TABLE at',i, t.count('<tr'))
print(re.sub(r'\s+',' ',t[i:i+2500]))
for m in list(re.finditer(r'Shares',t))[:3]: print('S::',re.sub(r'\s+',' ',t[max(0,m.start()-200):m.start()+300]))
