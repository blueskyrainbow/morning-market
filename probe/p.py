import urllib.request,xlrd
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
b=urllib.request.urlopen(urllib.request.Request("https://www.mcoscillator.com/data/osc_data/OSC-DATA.xls",headers=UA),timeout=30).read()
w=xlrd.open_workbook(file_contents=b)
for s in w.sheets():
    print('SHEET',s.name,s.nrows,s.ncols)
    for i in list(range(0,min(9,s.nrows)))+list(range(max(9,s.nrows-28),s.nrows)):
        print(i,[ (str(xlrd.xldate_as_datetime(c.value,w.datemode))[:10] if c.ctype==3 else c.value) for c in s.row(i)][:12])
