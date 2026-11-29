"""Probe source availability and schema; print metadata only, never commit raw unvalidated HTML."""
import requests
from datetime import date
from bs4 import BeautifulSoup
from urllib.parse import urlsplit
DAY="20261127"
sources=[
("eastmoney-limit","https://push2ex.eastmoney.com/getTopicZTPool",{"date":DAY,"Pageindex":0,"pagesize":1000,"sort":"fbt:asc","dpt":"wz.ztzt","ut":"7eea3edcaed734bea9cbfc24409ed989"}),
("agu-review","https://agu-app.com/daily/2026-11-27",None),
("dabanke","https://www.dabanke.com/ztgc.html",None)
]
for name,url,params in sources:
 try:
  r=requests.get(url,params=params,timeout=(6,16),headers={"User-Agent":"Mozilla/5.0 (compatible; daily-a-share-review/0.1)"});print(name,"status",r.status_code,"bytes",len(r.content),"url",urlsplit(r.url).netloc+r.url.split(urlsplit(r.url).netloc)[-1][:110])
  if name=="eastmoney-limit" and r.ok:
   obj=r.json();d=obj.get("data") or {};p=d.get("pool") or []
   print(name,"rc",obj.get("rc"),"qdate",d.get("qdate"),"tc",d.get("tc"),"pool_len",len(p),"keys",sorted(p[0]) if p else [])
  elif r.ok:
   soup=BeautifulSoup(r.text,"html.parser");tables=soup.find_all("table");print(name,"title",soup.title.get_text(" ",strip=True)[:90] if soup.title else "-", "tables",len(tables), "trs",sum(len(t.find_all("tr")) for t in tables), "text_has_417","417" in soup.get_text(" ",strip=True), "html_has_002242","002242" in r.text)
 except Exception as ex:print(name,"error",str(ex)[:220])
