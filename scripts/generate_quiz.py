import os
import json
import time
import random
import requests
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

CATEGORY_META = {
    "western":  {"prefix": "W", "name": "西洋美術史（古代〜1970年代の様式・作家・作品・美術理論）"},
    "japanese": {"prefix": "J", "name": "日本美術史（縄文〜近代の絵画・彫刻・仏教美術・流派）"},
    "modern":   {"prefix": "M", "name": "現代美術（1980年代以降の国際動向・現代作家・新表現）"},
    "craft":    {"prefix": "C", "name": "工芸・デザイン・東洋美術（近代デザイン史・伝統工芸・アジア美術）"},
    "basics":   {"prefix": "B", "name": "美術の基本（絵画技法・版画・色彩理論・修復保存・素材）"},
    "practice": {"prefix": "P", "name": "実践問題（美術館史・博物館法・文化財保護・キュレーション）"},
}

SEED_TOPICS = {
    "western": [
        "ラスコー洞窟", "パルテノン神殿", "ラオコーン像", "ビザンティン美術", "ロマネスク",
        "ゴシック建築", "ジョット・ディ・ボンドーネ", "ヤン・ファン・エイク", "ボッティチェッリ", "ラファエロ・サンティ",
        "ティツィアーノ・ヴェチェッリオ", "ピーテル・ブリューゲル", "カラヴァッジオ", "レンブラント・ファン・レイン", "ヨハネス・フェルメール",
        "ディエゴ・ベラスケス", "ピーテル・パウル・ルーベンス", "ニコラ・プッサン", "アントワーヌ・ヴァトー", "ジャック＝ルイ・ダヴィッド",
        "ウジェーヌ・ドラクロワ", "フランシスコ・デ・ゴヤ", "ギュスターヴ・クールベ", "エドゥアール・マネ", "ピエール＝オーギュスト・ルノワール",
        "エドガー・ドガ", "ポール・セザンヌ", "フィンセント・ファン・ゴッホ", "ポール・ゴーギャン", "ジョルジュ・スーラ",
        "アンリ・マティス", "パブロ・ピカソ", "ワシリー・カンディンスキー", "ピエト・モンドリアン", "サルバドール・ダリ"
    ],
    "japanese": [
        "縄文土器", "銅鐸", "法隆寺", "薬師寺", "阿修羅像",
        "鳥獣人物戯画", "源氏物語絵巻", "運慶", "快慶", "雪舟",
        "狩野正信", "狩野永徳", "長谷川等伯", "狩野探幽", "本阿弥光悦",
        "尾形光琳", "酒井抱一", "伊藤若冲", "与謝蕪村", "円山応挙",
        "曾我蕭白", "池大雅", "鈴木春信", "喜多川歌麿", "東洲斎写楽",
        "歌川広重", "歌川国芳", "渡辺崋山", "高橋由一", "黒田清輝",
        "青木繁", "横山大観", "菱田春草", "岸田劉生", "萬鉄五郎"
    ],
    "modern": [
        "マルセル・デュシャン", "アンディ・ウォーホル", "ロイ・リキテンスタイン", "ジャクソン・ポロック", "マーク・ロスコ",
        "イヴ・クライン", "ヨーゼフ・ボイス", "ナム・ジュン・パイク", "ドナルド・ジャッド", "ソル・ルウィット",
        "クリストとジャンヌ＝クロード", "ゲルハルト・リヒター", "アンゼルム・キーファー", "シンディ・シャーマン", "ジェフ・クーンズ",
        "ダミアン・ハースト", "オラファー・エリアソン", "アイ・ウェイウェイ", "草間彌生", "具体美術協会",
        "白髪一雄", "田中敦子", "もの派", "李禹煥", "関根伸夫",
        "赤瀬川原平", "横尾忠則", "森村泰昌", "杉本博司", "宮島達男",
        "奈良美智", "会田誠", "塩田千春", "名和晃平", "チームラボ"
    ],
    "craft": [
        "アール・ヌーヴォー", "アール・デコ", "バウハウス", "デ・ステイル", "ロシア構成主義",
        "ウィリアム・モリス", "アルフォンス・ミュシャ", "エミール・ガレ", "ル・コルビュジエ", "チャールズ・イームズ",
        "民藝運動", "柳宗悦", "濱田庄司", "河井寛次郎", "バーナード・リーチ",
        "北大路魯山人", "蒔絵", "螺鈿", "友禅", "西陣織",
        "有田焼", "九谷焼", "備前焼", "志野焼", "織部焼",
        "ガンダーラ美術", "マトゥラー美術", "敦煌莫高窟", "龍門石窟", "雲崗石窟",
        "青磁", "白磁", "景徳鎮", "高麗青磁", "ムガル絵画"
    ],
    "basics": [
        "テンペラ", "油彩", "水彩", "パステル", "木炭",
        "岩絵具", "膠", "和紙", "絹本", "紙本",
        "リトグラフ", "シルクスクリーン", "ドライポイント", "メゾチント", "アクアチント",
        "浮世絵", "線遠近法", "空気遠近法", "黄金比", "補色",
        "キアロスクーロ", "短縮法", "トロンプ・ルイユ", "コラージュ", "フロッタージュ",
        "デカルコマニー", "ドリッピング", "レディメイド", "インスタレーション", "パフォーマンス・アート",
        "表装", "屏風", "絵巻物", "フレスコ", "モザイク"
    ],
    "practice": [
        "大英博物館", "メトロポリタン美術館", "ニューヨーク近代美術館", "ポンピドゥー・センター", "オルセー美術館",
        "ウフィツィ美術館", "プラド美術館", "エルミタージュ美術館", "テート・モダン", "グッゲンハイム美術館",
        "東京国立博物館", "京都国立博物館", "奈良国立博物館", "国立西洋美術館", "東京国立近代美術館",
        "国立新美術館", "東京都現代美術館", "森美術館", "金沢21世紀美術館", "地中美術館",
        "大原美術館", "足立美術館", "博物館法", "文化財保護法", "国宝",
        "重要文化財", "学芸員", "キュレーター", "ホワイトキューブ", "ヴェネツィア・ビエンナーレ",
        "ドクメンタ", "瀬戸内国際芸術祭", "越後妻有アートトリエンナーレ", "修復", "著作権"
    ]
}

class QuizItem(BaseModel):
    grade: str = Field(description="「4級」「3級」「2級」「1級」のいずれか1つ")
    question: str = Field(description="4択の問題文。記事タイトル自体が正解になる場合は問題文中にその単語を含めない")
    choices: list[str] = Field(description="4つの選択肢（必ず4要素）")
    answer: int = Field(description="正解のインデックス番号（0〜3）")
    explanations: list[str] = Field(description="4つの選択肢それぞれの解説文（必ず4要素）")

class TopicList(BaseModel):
    topics: list[str] = Field(description="美術検定に出題されうるWikipedia日本語版の正確な記事タイトルのリスト")

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
WIKI_URL = "https://ja.wikipedia.org/w/api.php"
WIKI_HEADERS = {"User-Agent": "BijutsuKenteiQuizBot/2.0 (GitHub Actions)"}

def fetch_wiki_text(title: str):
    params = {
        "action": "query", "format": "json", "formatversion": "2",
        "redirects": "1", "titles": title, "prop": "extracts",
        "explaintext": "1", "exchars": "1800"
    }
    try:
        res = requests.get(WIKI_URL, headers=WIKI_HEADERS, params=params, timeout=15)
        res.raise_for_status()
        pages = res.json().get("query", {}).get("pages", [])
        if not pages or pages[0].get("missing"):
            return None, None
        return pages[0].get("title", title), pages[0].get("extract", "")
    except Exception as e:
        print(f"[Wiki Error] {title}: {e}")
        return None, None

def discover_related_topics(category_name: str, existing_titles: set) -> list[str]:
    sample_titles = random.sample(list(existing_titles), min(5, len(existing_titles)))
    raw_links = set()
    for t in sample_titles:
        try:
            res = requests.get(WIKI_URL, headers=WIKI_HEADERS, params={
                "action": "query", "format": "json", "formatversion": "2",
                "titles": t, "prop": "links", "plnamespace": "0", "pllimit": "50"
            }, timeout=15)
            pages = res.json().get("query", {}).get("pages", [])
            for link in pages[0].get("links", []) if pages else []:
                lt = link.get("title", "")
                if lt and lt not in existing_titles and not any(x in lt for x in ["年", "世紀", "一覧", "月", "日"]):
                    raw_links.add(lt)
        except Exception:
            pass

    if not raw_links:
        return []

    candidates = random.sample(list(raw_links), min(40, len(raw_links)))
    prompt = f"""
以下のWikipedia記事タイトル候補から、「{category_name}」の美術検定（1級〜4級）で出題価値が高い専門項目（作家名・作品名・美術様式・技法・美術館・美術制度など）を最大10個だけ選んでください。単なる地名・一般名詞・無関係な人物は除外してください。
候補: {", ".join(candidates)}
"""
    try:
        res = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=TopicList,
                temperature=0.2,
            ),
        )
        return json.loads(res.text).get("topics", [])
    except Exception as e:
        print(f"[Discover Error] {e}")
        return []

def generate_quiz(category_name: str, wiki_title: str, wiki_text: str):
    prompt = f"""
あなたは美術検定（1級〜4級）の作問委員です。
以下のWikipedia日本語版の記事本文を根拠に、美術検定の4択問題を1問作成してください。

【出題分野】{category_name}
【参照記事タイトル】{wiki_title}
【記事本文】
{wiki_text}

【作問ルール】
1. 基礎知識（4級・3級）から専門的・歴史的文脈や比較・制度（2級・1級）まで、記事内容の深さに合わせた適切な級を割り振る。
2. 「{wiki_title}」自体を正解の選択肢にする場合は、問題文の中に「{wiki_title}」を含めない。
3. 誤答の3選択肢も同時代・同分野の実在する作家・作品・用語を選び、質の高い4択にする。
4. explanationsは4選択肢それぞれがなぜ正解・不正解かを40〜75字程度で明確に解説する。
"""
    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=QuizItem,
                    temperature=0.4,
                ),
            )
            data = json.loads(response.text)
            if len(data.get("choices", [])) == 4 and len(data.get("explanations", [])) == 4:
                return data
        except Exception as e:
            print(f"[Retry {attempt + 1}/3] {wiki_title}: {e}")
            time.sleep(5)
    return None

def get_next_number(items: list) -> int:
    max_num = 0
    for item in items:
        parts = str(item.get("id", "")).split("-")
        if len(parts) == 2 and parts[1].isdigit():
            max_num = max(max_num, int(parts[1]))
    return max_num + 1

def main():
    batch_size = int(os.environ.get("BATCH_SIZE", "30"))
    per_cat_quota = max(1, batch_size // len(CATEGORY_META))
    os.makedirs("data", exist_ok=True)

    for cat_id, meta in CATEGORY_META.items():
        data_path = f"data/{cat_id}.json"
        if os.path.exists(data_path):
            with open(data_path, "r", encoding="utf-8") as f:
                items = json.load(f)
        else:
            items = []

        existing_titles = {item.get("wikiTitle") for item in items if item.get("wikiTitle")}
        next_num = get_next_number(items)

        queue = [t for t in SEED_TOPICS.get(cat_id, []) if t not in existing_titles]
        if len(queue) < per_cat_quota and existing_titles:
            discovered = discover_related_topics(meta["name"], existing_titles)
            queue.extend([t for t in discovered if t not in existing_titles and t not in queue])

        print(f"=== {meta['name']} (現在{len(items)}問 / 候補{len(queue)}件) ===")
        added = 0
        for raw_title in queue:
            if added >= per_cat_quota:
                break
            if raw_title in existing_titles:
                continue

            resolved_title, wiki_text = fetch_wiki_text(raw_title)
            if not wiki_text or resolved_title in existing_titles:
                continue

            quiz = generate_quiz(meta["name"], resolved_title, wiki_text)
            if quiz:
                q_id = f"{meta['prefix']}-{next_num:02d}"
                items.append({
                    "id": q_id,
                    "category": cat_id,
                    "grade": quiz["grade"],
                    "question": quiz["question"],
                    "choices": quiz["choices"],
                    "answer": quiz["answer"],
                    "explanations": quiz["explanations"],
                    "wikiTitle": resolved_title
                })
                existing_titles.add(resolved_title)
                existing_titles.add(raw_title)
                next_num += 1
                added += 1
                print(f"  [Added] {q_id} ({quiz['grade']}): {resolved_title}")
            time.sleep(3)

        with open(data_path, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
