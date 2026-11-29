"""Fetch a seven-session comparison window for five cycle research symbols.
Only publish a series if all trading dates and valid OHLC are present. 
"""
import json, math, os
from pathlib import Path
from datetime import date
ROOT=Path(__file__).resolve().parents[1]
DAY="2026-11-27"
DATES=["2026-11-19","2026-11-20","2026-11-23","2026-11-24","2026-11-25","2026-11-26","2026-11-27"]
CODES={"002242":"九阳股份","603278":"大业股份","002708":"光洋股份","002148":"北纬科技","600715":"文投控股"}
OUT=ROOT/"docs"/"reviews"/"2026-11-27-core-bars.json"
def value(x):
    f=float(x)
    if not math.isfinite(f) or f<=0: raise ValueError("Invalid OHLC")
    return round(f,4)
def main():
    import akshare as ak
    stocks={}
    failed={}
    for code,name in CODES.items():
        try:
            fn=getattr(ak,"stock_zh_a_hist_em",None) or getattr(ak,"stock_zh_a_hist")
            df=fn(symbol=code,period="daily",start_date="20261119",end_date="20261127",adjust="qfq")
            if df is None or df.empty:raise ValueError("No rows")
            required=["日期","开盘","最高","最低","收盘"]
            if not set(required).issubset(df.columns):raise ValueError("Missing columns")
            rows={}
            for _,r in df.iterrows():
                d=str(r["日期"])[:10]
                if d not in DATES:continue
                if d in rows:raise ValueError("Duplicate date "+d)
                o,h,l,c=map(value,(r["开盘"],r["最高"],r["最低"],r["收盘"]))
                if not (l<=min(o,c)<=max(o,c)<=h):raise ValueError("Invalid OHLC bounds")
                rows[d]={"date":d,"open":o,"high":h,"low":l,"close":c}
            if sorted(rows)!=DATES:raise ValueError(f"Days insufficient {sorted(rows)}")
            base=rows[DATES[0]]["close"]
            stocks[code]={"name":name,"baseline_close":base,"bars":[rows[d] for d in DATES],
                          "first_observed_date":DATES[0],"last_observed_date":DATES[-1],
                          "adjust":"qfq","source":"AkShare stock_zh_a_hist (东财复权日K)"}
        except Exception as ex:
            failed[code]=str(ex)[:230]
        print(code,name,"verified" if code in stocks else "unavailable", failed.get(code,""))
    result={"schema":"cycle-core-ohlc-v1","end_date":DAY,"session_dates":DATES,"stocks":stocks,
            "failed":failed,"complete_stocks":len(stocks),
            "source_note":"每条序列均以2026-11-19收盘为基准；前复权日K，仅用于比较同一日期范围的相对强弱。缺日股票不进入对比。"}
    if not stocks:raise RuntimeError("No fully verified core OHLC series; keep prior state untouched")
    OUT.parent.mkdir(parents=True,exist_ok=True)
    p=OUT.with_suffix(".json.tmp")
    p.write_text(json.dumps(result,ensure_ascii=False,separators=(",",":"),allow_nan=False),encoding="utf-8")
    os.replace(p,OUT)
    print("Verified core series",len(stocks),"failed",len(failed))
if __name__=="__main__":main()
