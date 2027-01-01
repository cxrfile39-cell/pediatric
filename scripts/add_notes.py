#!/usr/bin/env python3
"""把新指引的重點寫進 site/notes.json（每週 Claude 排程使用；只用標準函式庫）。

  python3 scripts/add_notes.py --list            列出尚未評估的近期新指引（notes_recent.json）
  python3 scripts/add_notes.py --add new.json    驗證後寫入
new.json 格式：
{"items":[{"spec":"infectious","topic":"主題英文名","text":"English sentence.","pmid":"12345678","full":false}],
 "refs":{"12345678":"First AB, et al. Title. Journal. 2026;1:2-3."},
 "skip":{"23456789":"不收錄原因"}}
同科同名的 topic 會併入，沒有就新增。full=true 表示依全文撰寫（頁面標 †）。
評估過的 PMID 記在 scripts/notes_seen.json，下次不再列出。任何一筆不合格就全部不寫入。
"""
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTES, RECENT, SEEN = ROOT / "site/notes.json", ROOT / "site/notes_recent.json", ROOT / "scripts/notes_seen.json"


def load(p, default=None):
    return json.loads(p.read_text("utf-8")) if p.exists() else default


def main():
    notes, seen = load(NOTES), load(SEEN, {})
    if sys.argv[1:2] == ["--list"]:
        rec = load(RECENT)
        todo = [i for i in rec["items"] if i["pmid"] not in seen and i["pmid"] not in notes["refs"]]
        print(f"更新 {rec['updated']}，涵蓋 {rec['from']}～{rec['to']}；待評估 {len(todo)} 篇")
        ids = {s["name"]: s["id"] for s in notes["specialties"]}
        for i in todo:
            print(i["pmid"], i["date"], i["journal"], "|", i["title"], "|", ",".join(ids.get(s, s) for s in i["specialties"]))
        return
    if sys.argv[1:2] != ["--add"] or len(sys.argv) != 3:
        sys.exit(__doc__)
    new, err = load(Path(sys.argv[2])), []
    items, refs, skip = new.get("items", []), new.get("refs", {}), new.get("skip", {})
    specs = {s["id"]: s for s in notes["specialties"]}
    have = {it["text"] for s in notes["specialties"] for t in s["topics"] for it in t["items"]}
    for n, it in enumerate(items, 1):
        p, txt = str(it.get("pmid", "")), it.get("text", "").strip()
        if it.get("spec") not in specs: err.append(f"第 {n} 筆：沒有這個分科 {it.get('spec')}")
        if not it.get("topic", "").strip(): err.append(f"第 {n} 筆：缺 topic")
        if not re.fullmatch(r"\d{6,9}", p): err.append(f"第 {n} 筆：PMID 格式錯誤 {p}")
        if p not in refs and p not in notes["refs"]: err.append(f"第 {n} 筆：refs 沒有 {p}")
        if not txt or re.search(r"[\u4e00-\u9fff]", txt + it.get("topic", "")): err.append(f"第 {n} 筆：內容必須是英文")
        if txt in have: err.append(f"第 {n} 筆：內容重複")
        have.add(txt)
    used = {str(i.get("pmid")) for i in items}
    err += [f"refs {p} 沒有被引用" for p in refs if p not in used]
    err += [f"{p} 同時收錄又略過" for p in skip if p in used]
    if err:
        sys.exit("未寫入：\n" + "\n".join(err))
    for it in items:
        s, p = specs[it["spec"]], str(it["pmid"])
        t = next((t for t in s["topics"] if t["topic"].lower() == it["topic"].strip().lower()), None)
        if t is None:
            t = {"topic": it["topic"].strip(), "items": []}
            s["topics"].append(t)
        t["items"].append({"text": it["text"].strip(), "refs": [p], **({"full": True} if it.get("full") else {})})
        if p not in notes["refs"]:
            notes["refs"][p] = {"pmid": p, "cite": refs[p].strip(), "url": f"https://pubmed.ncbi.nlm.nih.gov/{p}/"}
        seen[p] = "收錄"
    seen.update(skip)
    if items:
        notes["updated"] = (datetime.now(timezone.utc) + timedelta(hours=8)).strftime("%Y-%m-%d")
        NOTES.write_text(json.dumps(notes, ensure_ascii=False, indent=0) + "\n", "utf-8")
    SEEN.write_text(json.dumps(seen, ensure_ascii=False, indent=0) + "\n", "utf-8")
    print(f"寫入 {len(items)} 條、{len(refs)} 筆來源；略過 {len(skip)} 篇")


if __name__ == "__main__":
    main()
