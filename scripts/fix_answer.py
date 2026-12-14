import glob, json

def fix_quiz_item(item: dict) -> bool:
    exps = item.get("explanations", [])
    ans = item.get("answer")
    if len(exps) != 4 or not isinstance(ans, int):
        return False

    pos_words = ("正解です", "正しい記述", "適切です", "合致しています")
    neg_words = ("ではありません", "ではない", "誤り", "不適切", "目的としたものではなく", "対象外")

    likely_correct = []
    for idx, text in enumerate(exps):
        has_pos = any(w in text for w in pos_words)
        has_neg = any(w in text for w in neg_words)
        if has_pos and not has_neg:
            likely_correct.append(idx)

    if len(likely_correct) == 1 and likely_correct[0] != ans:
        print(f"[Fixed] {item.get('id')}: answer {ans} -> {likely_correct[0]} ({item.get('wikiTitle')})")
        item["answer"] = likely_correct[0]
        return True
    return False

def main():
    total_fixed = 0
    for path in sorted(glob.glob("data/*.json")):
        if path.endswith(("reports.json", "skip_titles.json")):
            continue
        with open(path, "r", encoding="utf-8") as f:
            items = json.load(f)
        if not isinstance(items, list):
            continue
        changed = False
        for item in items:
            if fix_quiz_item(item):
                changed = True
                total_fixed += 1
        if changed:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(items, f, ensure_ascii=False, indent=2)
    print(f"完了！合計 {total_fixed} 問の正答ズレを自動修復しました。")

if __name__ == "__main__":
    main()
