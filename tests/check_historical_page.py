"""Static validity checks for the 2026-11-27 full-pool research page."""
import json,re
from pathlib import Path
root=Path(__file__).resolve().parents[1]
data=json.loads((root/"docs/reviews/2026-11-27-limit-pool.json").read_text(encoding="utf-8"))
assert data["trade_date"]=="2026-11-27"
assert str(data["provider_response_date"])=="20261127"
assert data["verified_count"]==len(data["stocks"])==417
assert len({s["code"] for s in data["stocks"]})==417
assert data["matched_stocks"]+data["unmatched_stocks"]==417
assert sum(bool(s["subtopics"]) for s in data["stocks"])==data["matched_stocks"]
assert all(re.fullmatch(r"\d{6}",s["code"]) for s in data["stocks"])
assert all(s["first_seal"] is None or re.fullmatch(r"\d{2}:\d{2}:\d{2}",s["first_seal"]) for s in data["stocks"])
assert all(s["consecutive_boards"] is None or s["consecutive_boards"]>0 for s in data["stocks"])
html=(root/"docs/history.html").read_text(encoding="utf-8")
assert "loadLimitPool(date)" in html
assert "lpSort" in html
assert "lpIndustry" in html
assert "unmatched_stocks" in html
assert "研究身份" in html
print("417 verified stocks, matching accounting and page hooks OK.")
