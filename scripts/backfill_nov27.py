"""Historical date-verified 2026-11-27 full limit-up pool + source-labelled subthemes.

Never treat an incompletely mapped subtopic as an entire industry/sector. Uses
public Eastmoney limit-up pool with strict qdate/total/unique-code validation.
"""
import json, os, re
from pathlib import Path
from datetime import date
import requests
ROOT=Path(__file__).resolve().parents[1]
DATE="2026-11-27"
STAMP="20261127"
DATA_PATH=ROOT/"docs"/"reviews"/"2026-11-27-limit-pool.json"
SUBTOPIC_PATH=ROOT/"docs"/"reviews"/"2026-11-27-subtopics.json"
EXPECTED=417

def normalize(s):
    return re.sub(r"\s+","",str(s or "")).replace("＊","*")

def main():
    u="https://push2ex.eastmoney.com/getTopicZTPool"
    params={"date":STAMP,"Pageindex":0,"pagesize":1000,"sort":"fbt:asc",
            "dpt":"wz.ztzt","ut":"7eea3edcaed734bea9cbfc24409ed989"}
    r=requests.get(u,params=params,headers={"User-Agent":"Mozilla/5.0"},timeout=(8,20))
    r.raise_for_status()
    doc=r.json()
    body=doc.get("data",{}) if isinstance(doc,dict) else {}
    pool=body.get("pool")
    if doc.get("rc")!=0 or str(body.get("qdate"))!=STAMP:
        raise ValueError("Historical limit-up pool date/status unverified")
    if not isinstance(pool,list) or type(body.get("tc")) is not int or body["tc"]!=len(pool) or len(pool)!=EXPECTED:
        raise ValueError(f"Historical pool incomplete: {len(pool) if isinstance(pool,list) else None}/{body.get('tc')}, expected {EXPECTED}")
    rows=[]
    codes=set()
    names={}
    for x in pool:
        code=x.get("c")
        if not isinstance(code,str) or not re.fullmatch(r"\d{6}",code) or code in codes:
            raise ValueError("Duplicate/invalid stock code")
        codes.add(code)
        name=normalize(x.get("n"))
        if not name:raise ValueError("Missing stock name")
        names.setdefault(name,[]).append(code)
        raw_time=x.get("fbt")
        if raw_time is None: time_value=None
        else:
            t=str(raw_time).strip().zfill(6)
            time_value=f"{t[:2]}:{t[2:4]}:{t[4:]}" if re.fullmatch(r"\d{6}",t) and int(t[:2])<24 and int(t[2:4])<60 and int(t[4:])<60 else None
        rows.append({
            "code":code,"name":name,
            "first_seal":time_value,
            "consecutive_boards":x.get("lbc") if isinstance(x.get("lbc"),int) else None,
            "opened_count":x.get("zbc") if isinstance(x.get("zbc"),int) else None,
            "pct":round(float(x["zdp"]),2) if x.get("zdp") is not None else None,
            "turnover_yuan":round(float(x["amount"]),2) if x.get("amount") is not None else None,
            "industry":x.get("hybk") or None,
            "subtopics":[],
            "research_identity":None
        })
    by_code={x["code"]:x for x in rows}
    raw=json.loads(SUBTOPIC_PATH.read_text(encoding="utf-8"))
    missing=[]
    total_tags=0
    topic_stats={}
    for group in raw.get("groups",[]):
        topic=group["name"]
        matched=0
        for item in group.get("items",[]):
            name=normalize(item.get("name"))
            possibles=names.get(name,[])
            if len(possibles)!=1:
                missing.append({"topic":topic,"name":name,"reason":"absent_or_ambiguous"})
                continue
            stock=by_code[possibles[0]]
            if topic not in stock["subtopics"]:stock["subtopics"].append(topic);total_tags+=1
            matched+=1
        topic_stats[topic]={"source_records":len(group.get("items",[])),"matched_limit_up":matched,
                            "complete_membership_verified":False,
                            "description":"该主题匹配到的样本股，不是本题材所有涨停股"}
    identities={"002242":"跨周期情绪标尺","603278":"10月机器人老周期核心",
                "002708":"10月机器人老周期核心",
                "002148":"11月新周期核心候选","600715":"传媒/AI应用历史核心"}
    for code,tag in identities.items():
        if code in by_code:by_code[code]["research_identity"]=tag
    rows.sort(key=lambda x:(x["first_seal"] or "99:99:99",x["code"]))
    result={
        "schema":"verified-closed-limit-pool-v1",
        "trade_date":DATE,"data_source":"东方财富历史涨停池 getTopicZTPool",
        "provider_response_date":body["qdate"],"provider_total":body["tc"],
        "verified_count":len(rows),"date_verified":True,
        "category_source":"题材雷达2026-11-27人工整理的11个细分主题样本（按股票简称精准匹配）",
        "category_status":"partial-source-labelled","topic_stats":topic_stats,
        "matched_tag_count":total_tags,
        "matched_stocks":sum(bool(s["subtopics"]) for s in rows),
        "unmatched_stocks":sum(not s["subtopics"] for s in rows),
        "unmatched_sample_names":missing,
        "notes":[
            "417只涨停底表是全量日期校验结果；主题归类只覆盖部分来源样本，不把未归类股票认为不属于该题材。",
            "所属行业来自东财原始字段hybk；它不是全部题材概念，不能简单作为11月27日涨停原因。",
            "历史核心标签独立于本日主题归属；本日未涨停的历史核心不在本表。",
            "首次封板及开板次数来自东财历史接口，未额外与逐笔成交明细比对。",
            "历史行情中的日内时间和连板仅代表来源口径。"
        ],"stocks":rows
    }
    DATA_PATH.parent.mkdir(parents=True,exist_ok=True)
    tmp=DATA_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(result,ensure_ascii=False,separators=(",",":"),allow_nan=False),encoding="utf-8")
    os.replace(tmp,DATA_PATH)
    print(json.dumps({"date":DATE,"verified":len(rows),"matched_stocks":result["matched_stocks"],"unmatched_stocks":result["unmatched_stocks"],"sample_name_misses":len(missing),"topic_stats":topic_stats},ensure_ascii=False))

if __name__=="__main__":
    main()
