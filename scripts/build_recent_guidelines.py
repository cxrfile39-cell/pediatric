#!/usr/bin/env python3
"""從週報存檔整理「近 N 週新指引」，輸出 site/notes_recent.json 供重點筆記頁顯示。

每週 fetch_pubmed.py 跑完後執行；只用標準函式庫。
收錄條件：週報分類為 Guideline，且 PubMed 文章類型為 guideline／consensus 或標題為指引／共識的寫法；
排除標題顯示為「遵從指引的研究、評估、回顧」等非指引文章。
"""
import json
import os
import re
from datetime import datetime, timezone

SITE = os.path.join(os.path.dirname(__file__), "..", "site")
WEEKS = int(os.environ.get("RECENT_GUIDELINE_WEEKS", "12"))

# 週報的 Guideline 分類較寬（標題含 guideline 即算），這裡再篩一次，排除「遵從指引的研究」等非指引文章
GOOD = re.compile(r"clinical practice guidelines?|practice guidelines?|guidelines? (on|for)\b|guideline update|"
                  r"consensus (statement|recommendations?|guidelines?)|expert consensus|consensus-based|"
                  r"position (statement|paper)|practice parameters?|recommendations? (for|on|from)\b|"
                  r"\bguidelines?[:.]?$|guidelines? \d{4}|\d{4} .*guidelines?|compendium|delphi", re.I)
BAD = re.compile(r"cohort|retrospective|adherence|complian|survey|cross-sectional|concordan|implement|according to|"
                 r"under the|following the|questionnaire|audit|case report|evaluation of|evaluating|assessment of|"
                 r"language model|chatgpt|\bstudy\b|associations?|barriers|knowledge|perspectives?|attitudes|"
                 r"proportion|impact of|changes in|comparison of|systematic review|scoping review|review of|"
                 r"appraisal|real-world|validation|uptake|attainment|research gaps?|viewpoint|performance|patterns|"
                 r"framework|from guidelines|are we following|mediation", re.I)


def is_guideline(a):
    pt = " ".join(a.get("pubTypes") or []).lower()
    title = a.get("title") or ""
    if BAD.search(title):
        return False
    return "guideline" in pt or "consensus" in pt or bool(GOOD.search(title))


def main():
    with open(os.path.join(SITE, "archive", "index.json"), encoding="utf-8") as f:
        index = json.load(f)
    index = sorted(index, key=lambda w: w["week"], reverse=True)[:WEEKS]

    seen, items = set(), []
    for w in index:
        path = os.path.join(SITE, w["file"])
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        for a in data.get("articles", []):
            key = re.sub(r"[^a-z0-9]", "", (a.get("title") or "").lower())
            if a.get("type") != "Guideline" or a.get("pmid") in seen or key in seen or not is_guideline(a):
                continue
            seen.update([a.get("pmid"), key])
            items.append({
                "pmid": a.get("pmid"),
                "title": a.get("title", ""),
                "journal": a.get("journal", ""),
                "date": a.get("date", ""),
                "week": w["week"],
                "specialties": a.get("specialties", []),
                "if": a.get("if"),
            })

    items.sort(key=lambda x: (x["date"] or "", x["pmid"] or ""), reverse=True)
    out = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "weeks": len(index),
        "from": index[-1]["from"] if index else "",
        "to": index[0]["to"] if index else "",
        "items": items,
    }
    with open(os.path.join(SITE, "notes_recent.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"notes_recent.json: {len(items)} guidelines from {len(index)} weeks")


if __name__ == "__main__":
    main()
