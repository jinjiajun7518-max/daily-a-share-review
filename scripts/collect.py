"""Daily A-share post-close snapshot; never publish unverified/stale data as current.
Uses open-source/public AkShare and Eastmoney interfaces; strictly validate response date.
"""
import json, os, re, sys
from pathlib import Path
from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
TZ = ZoneInfo("Asia/Shanghai")
MIN_STOCKS = int(os.getenv("MIN_VALID_STOCKS", "5300"))

def last_session(now):
    import exchange_calendars as xc
    cal = xc.get_calendar("XSHG")
    d = now.date()
    if not (now.hour >= 16 and cal.is_session(d.isoformat())):
        d = cal.date_to_session((d - timedelta(days=1)).isoformat(), direction="previous").date()
    return d

def prices():
    import akshare as ak
    df = ak.stock_zh_a_spot_em()
    required = {"代码", "名称", "最新价", "昨收", "成交额"}
    if not required.issubset(set(df.columns)):
        raise ValueError("报价缺必要列: " + repr(sorted(required - set(df.columns))))
    import pandas as pd
    rows, codes = [], set()
    for r in df.to_dict("records"):
        c = str(r.get("代码", "")).strip()
        if not re.fullmatch(r"\d{6}", c):
            continue
        if c in codes:
            raise ValueError("报价出现重复代码: " + c)
        codes.add(c)
        try:
            close, prev = float(r["最新价"]), float(r["昨收"])
            if not 0 < close < 100000 or not 0 < prev < 100000:
                continue
            pct = (close / prev - 1) * 100
            amount = float(r.get("成交额") or 0)
            if not -100 < pct < 200 or amount < 0:
                continue
        except (TypeError, ValueError):
            continue
        rows.append({"code": c, "name": str(r["名称"]), "close": close,
                     "prev_close": prev, "pct": round(pct, 3),
                     "amount_yuan": round(amount, 2)})
    if len(rows) < MIN_STOCKS:
        raise ValueError(f"有效报价{len(rows)} < 最低覆盖数{MIN_STOCKS}")
    return sorted(rows, key=lambda x: x["code"])

def pool(day, kind):
    import requests
    endpoints = {"closed": ("getTopicZTPool", "lbc", 10000),
                 "broken": ("getTopicZBPool", None, 5000),
                 "down": ("getTopicDTPool", None, 10000)}
    endpoint, boardkey, cap = endpoints[kind]
    params = {"date": day.strftime("%Y%m%d"), "Pageindex": 0, "pagesize": cap,
              "sort": "fbt:asc", "dpt": "wz.ztzt",
              "ut": "7eea3edcaed734bea9cbfc24409ed989"}
    resp = requests.get(f"https://push2ex.eastmoney.com/{endpoint}",
                        params=params, timeout=(5, 15))
    resp.raise_for_status()
    data = resp.json()
    obj = data.get("data", {}) if isinstance(data, dict) else {}
    arr = obj.get("pool")
    if data.get("rc") != 0 or obj.get("qdate") != day.strftime("%Y%m%d"):
        raise ValueError(f"{kind}涨跌停池响应日期不符")
    if not isinstance(arr, list) or type(obj.get("tc")) is not int or obj["tc"] != len(arr) or len(arr) >= cap:
        raise ValueError(f"{kind}池数量不完整")
    seen, rows = set(), []
    for r in arr:
        code = r.get("c")
        if not isinstance(code, str) or not re.fullmatch(r"\d{6}", code) or code in seen:
            raise ValueError(f"{kind}池代码异常")
        seen.add(code)
        board = r.get(boardkey) if boardkey else None
        if boardkey and (type(board) is not int or board < 1):
            raise ValueError(f"{kind}池连板字段异常")
        rows.append({"code": code, "name": r.get("n") or code,
                     "boards": board, "first_seal": r.get("fbt"),
                     "opens": r.get("zbc"), "amount_yuan": r.get("cje")})
    return rows

def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    os.replace(tmp, path)

def main():
    now = datetime.now(TZ)
    d = last_session(now)
    if now.date() != d or now.time() < time(16):
        print("非有效的当日收盘采集窗口，跳过；保留历史快照:", d.isoformat())
        return
    print("采集交易日:", d, "时刻:", now.isoformat())
    stocks = prices()
    pools, source_errors = {}, {}
    for kind in ("closed", "broken", "down"):
        try:
            pools[kind] = pool(d, kind)
        except Exception as exc:
            pools[kind] = None
            source_errors[kind] = str(exc)[:220]
    if pools["closed"] is not None and pools["broken"] is not None:
        c = {x["code"] for x in pools["closed"]}
        b = {x["code"] for x in pools["broken"]}
        if c & b:
            source_errors["broken"] = "炸板池与封板池有重复代码"
            pools["broken"] = None
    stats = {"total": len(stocks),
             "up": sum(x["pct"] > 0.001 for x in stocks),
             "down": sum(x["pct"] < -0.001 for x in stocks),
             "flat": sum(abs(x["pct"]) <= 0.001 for x in stocks),
             "turnover_yuan": round(sum(x["amount_yuan"] for x in stocks), 2)}
    values = {k: (len(v) if v is not None else None) for k, v in pools.items()}
    closed, broken = values["closed"], values["broken"]
    values["seal_rate"] = round(closed / (closed + broken) * 100, 2) if closed is not None and broken is not None and closed + broken else None
    quality = "complete" if all(v is not None for v in pools.values()) else "partial"
    snapshot = {"schema": "ashare-postclose-v1", "trade_date": d.isoformat(),
                "collected_at_cn": now.isoformat(), "status": quality,
                "prices_source": "akshare_eastmoney_spot_after_close",
                "prices_date_evidence": "collection_window_only_not_row_verified",
                "min_coverage": MIN_STOCKS, "stats": stats, "metrics": values,
                "pool_errors": source_errors, "limit_pools": pools,
                "top_gainers": sorted(stocks, key=lambda x: x["pct"], reverse=True)[:100],
                "note": "行情交易日期通过当日收盘采集窗口限定，但逐条日期未验证；概念与涨停原因未覆盖。"
                }
    out = ROOT / "docs" / "data" / "snapshots" / (d.isoformat() + ".json")
    if out.exists():
        old = json.loads(out.read_text(encoding="utf-8"))
        if old.get("status") == "complete" and quality != "complete":
            print("已有完整快照，拒绝用不完整数据覆盖")
            return
    write_json(out, snapshot)
    latest = ROOT / "docs" / "data" / "latest.json"
    if latest.exists():
        previous = json.loads(latest.read_text(encoding="utf-8"))
        if previous.get("trade_date", "") > d.isoformat():
            raise ValueError("拒绝以旧日期覆盖新的已发布快照")
    write_json(latest, snapshot)
    print(json.dumps({"trade_date": d.isoformat(), "stocks": len(stocks),
                      "quality": quality, "pools": values,
                      "errors": source_errors}, ensure_ascii=False))

if __name__ == "__main__":
    main()
