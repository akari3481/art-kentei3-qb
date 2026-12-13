import os, json, time, random, threading, requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

MODEL_NAME = "gemini-3.5-flash-lite"
MAX_WORKERS = 5
MIN_API_INTERVAL = 0.8
MAX_RUNTIME_SEC = 330
QUESTIONS_PER_ARTICLE = 3
MAX_TOTAL_QUESTIONS = 1200
SKIP_CACHE_PATH = "data/skip_titles.json"

CATEGORY_META = {
    "western":  {"prefix": "W", "name": "西洋美術史（古代〜1970年代の様式・作家・代表作・建築）"},
    "japanese": {"prefix": "J", "name": "日本美術史（縄文〜近代の絵画・彫刻・建築・流派・伝統工芸）"},
    "modern":   {"prefix": "M", "name": "現代美術（1980年代以降の国際動向・現代作家・新しい表現）"},
    "craft":    {"prefix": "C", "name": "工芸・デザイン・東洋美術（近代デザイン・建築・日本の工芸・アジア美術）"},
    "basics":   {"prefix": "B", "name": "美術の基本（絵画技法・版画・色彩の基本・画材・表装・保存）"},
    "practice": {"prefix": "P", "name": "実践問題（国内外の主要美術館・学芸員の仕事・文化財制度・芸術祭）"},
}

SEED_TOPICS = {
    "western": [
        "モナ・リザ", "最後の晩餐", "ヴィーナスの誕生", "アテネの学堂", "ダビデ像", "ひまわり", "星月夜", "睡蓮", "印象・日の出", "民衆を導く自由の女神",
        "落穂拾い", "真珠の耳飾りの少女", "夜警", "ラス・メニーナス", "叫び", "接吻", "ミロのヴィーナス", "裸のマハ", "貢の銭", "ゲルニカ",
        "ルネサンス", "マニエリスム", "バロック", "ロココ", "新古典主義", "ロマン主義", "写実主義", "印象派", "ポスト印象派", "フォーヴィスム",
        "キュビスム", "未来派", "ダダイスム", "シュルレアリスム", "表現主義", "レオナルド・ダ・ヴィンチ", "ミケランジェロ", "ラファエル・サンティ", "ボッティチェリ", "マザッチョ",
        "アルブレヒト・デューラー", "カラヴァッジオ", "レンブラント・ファン・レイン", "ヨハネス・フェルメール", "ディエゴ・ベラスケス", "フランシスコ・デ・ゴヤ", "ウジェーヌ・ドラクロワ", "エドゥアール・マネ", "クロード・モネ", "ポール・セザンヌ",
        "フィンセント・ファン・ゴッホ", "アンリ・マティス", "パブロ・ピカソ", "ワシリー・カンディンスキー", "サルバドール・ダリ", "パルテノン神殿", "ジャポニスム", "ヴァニタス", "イコン", "頽廃芸術展"
    ],
    "japanese": [
        "風神雷神図屏風", "富嶽三十六景", "見返り美人図", "鳥獣人物戯画", "源氏物語絵巻", "伴大納言絵巻", "洛中洛外図", "松林図屏風", "燕子花図屏風", "紅白梅図屏風",
        "動植綵絵", "阿修羅像", "金剛力士像", "普賢菩薩", "法隆寺", "東大寺", "平等院鳳凰堂", "姫路城", "桂離宮", "日光東照宮",
        "縄文土器", "須恵器", "埴輪", "銅鐸", "水墨画", "大和絵", "絵巻物", "狩野派", "琳派", "浮世絵",
        "運慶", "快慶", "寄木造", "雪舟", "狩野永徳", "長谷川等伯", "本阿弥光悦", "俵屋宗達", "尾形光琳", "伊藤若冲",
        "円山応挙", "鈴木春信", "葛飾北斎", "歌川広重", "喜多川歌麿", "東洲斎写楽", "黒田清輝", "横山大観", "菱田春草", "岸田劉生",
        "藤田嗣治", "国吉康雄", "林忠正", "ジョサイア・コンドル", "アントニオ・フォンタネージ", "頂相", "正倉院", "曼荼羅"
    ],
    "modern": [
        "マルセル・デュシャン", "泉 (デュシャン)", "アンディ・ウォーホル", "ロイ・リキテンスタイン", "ジャクソン・ポロック", "マーク・ロスコ", "イヴ・クライン", "ヨーゼフ・ボイス", "ナム・ジュン・パイク", "ドナルド・ジャッド",
        "クリストとジャンヌ＝クロード", "ゲルハルト・リヒター", "シンディ・シャーマン", "ジェフ・クーンズ", "ダミアン・ハースト", "オラファー・エリアソン", "バンクシー", "キース・ヘリング", "ジャン＝ミシェル・バスキア", "草間彌生",
        "岡本太郎", "具体美術協会", "もの派", "李禹煥", "横尾忠則", "森村泰昌", "杉本博司", "宮島達男", "奈良美智", "村上隆",
        "会田誠", "塩田千春", "名和晃平", "チームラボ", "ポップアート", "抽象表現主義", "ミニマリズム", "コンセプチュアル・アート", "ランド・アート", "パフォーマンス・アート",
        "メディアアート", "インスタレーション", "レディメイド", "サイトスペシフィック・アート", "フルクサス", "ハプニング", "アール・ブリュット"
    ],
    "craft": [
        "アーツ・アンド・クラフツ運動", "アール・ヌーヴォー", "アール・デコ", "クライスラー・ビルディング", "バウハウス", "デ・ステイル", "ロシア構成主義", "ウィリアム・モリス", "アルフォンス・ミュシャ", "エミール・ガレ",
        "ル・コルビュジエ", "チャールズ・イームズ", "フランク・ロイド・ライト", "アントニ・ガウディ", "民藝運動", "柳宗悦", "濱田庄司", "河井寛次郎", "バーナード・リーチ", "北大路魯山人",
        "蒔絵", "螺鈿", "友禅", "西陣織", "有田焼", "九谷焼", "備前焼", "志野焼", "織部焼", "楽焼",
        "輪島塗", "ガンダーラ美術", "敦煌莫高窟", "雲崗石窟", "青磁", "白磁", "景徳鎮", "高麗青磁", "インダストリアルデザイン", "タイポグラフィ"
    ],
    "basics": [
        "油彩", "テンペラ", "フレスコ", "水彩", "パステル", "木炭", "岩絵具", "プルシアン・ブルー", "ラピスラズリ", "膠",
        "和紙", "絹本", "紙本", "木版画", "錦絵", "リトグラフ", "シルクスクリーン", "エッチング", "ドライポイント", "メゾチント",
        "アクアチント", "線遠近法", "空気遠近法", "スフマート", "キアロスクーロ", "短縮法", "トロンプ・ルイユ", "黄金比", "補色", "三原色",
        "コラージュ", "フロッタージュ", "デカルコマニー", "ドリッピング", "レリーフ", "鋳造", "表装", "掛軸", "屏風", "襖絵",
        "モザイク", "ステンドグラス", "写真術", "ダゲレオタイプ", "カメラ・オブスクラ", "ペンティメント", "修復", "カンヴァス"
    ],
    "practice": [
        "ルーヴル美術館", "オルセー美術館", "ポンピドゥー・センター", "大英博物館", "ナショナル・ギャラリー", "テート・モダン", "メトロポリタン美術館", "ニューヨーク近代美術館", "グッゲンハイム美術館", "ウフィツィ美術館",
        "プラド美術館", "エルミタージュ美術館", "東京国立博物館", "京都国立博物館", "奈良国立博物館", "国立西洋美術館", "東京国立近代美術館", "国立新美術館", "東京都現代美術館", "森美術館",
        "金沢21世紀美術館", "地中美術館", "大原美術館", "足立美術館", "学芸員", "キュレーター", "博物館法", "文化財保護法", "国宝", "重要文化財",
        "世界遺産", "ホワイトキューブ", "サロン・ド・パリ", "落選展", "ヴェネツィア・ビエンナーレ", "ドクメンタ", "瀬戸内国際芸術祭", "越後妻有アートトリエンナーレ", "パブリックアート", "著作権"
    ]
}

class QuizItem(BaseModel):
    grade: str = Field(description="「4級」「3級」「2級」「1級」のいずれか1つ")
    use_image: bool = Field(description="記事自体が作品・建築物であり、かつ添付画像がその作品・建築物である場合のみTrue。人物記事や無関係画像の場合は必ずFalse")
    question: str = Field(description="美術検定の過去問らしい1〜2文の簡潔な問題文")
    choices: list[str] = Field(description="4つの選択肢（4・3級は単語や短い組み合わせ、2級は単語または45字以内の簡潔な1文。必ず4要素）")
    answer: int = Field(description="正解のインデックス番号（0〜3）")
    explanations: list[str] = Field(description="4つの選択肢それぞれの正誤理由＋周辺知識を補充する解説文（必ず4要素）")

class QuizBatch(BaseModel):
    quizzes: list[QuizItem] = Field(description="本問1問＋周辺知識の類題2問の計3問リスト")

class TopicList(BaseModel):
    topics: list[str] = Field(description="美術検定に出題されうるWikipedia日本語版の正確な記事タイトルのリスト")

class RateLimiter:
    def __init__(self, min_interval: float):
        self.min_interval = min_interval
        self.lock = threading.Lock()
        self.last_call = 0.0
    def wait(self):
        with self.lock:
            wait_time = self.last_call + self.min_interval - time.monotonic()
            if wait_time > 0:
                time.sleep(wait_time)
            self.last_call = time.monotonic()

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
rate_limiter = RateLimiter(MIN_API_INTERVAL)
WIKI_URL = "https://ja.wikipedia.org/w/api.php"
WIKI_HEADERS = {"User-Agent": "BijutsuKenteiQuizBot/8.3 (Force120Batch)"}

BAD_IMG_WORDS = [".svg", "icon", "logo", "flag_of", "commons-", "map", "location", "signature", "grave", "tomb", "plaque", "eskolak", "escuela", "street", "station", "portrait"]

def fetch_wiki_batch(titles: list[str]) -> tuple[dict[str, tuple[str, str, str]], list[str]]:
    found, failed = {}, []
    for i in range(0, len(titles), 20):
        chunk = titles[i:i + 20]
        params = {"action": "query", "format": "json", "formatversion": "2", "redirects": "1", "titles": "|".join(chunk), "prop": "extracts|pageimages", "explaintext": "1", "exchars": "3000", "piprop": "thumbnail|name", "pithumbsize": "600"}
        try:
            res = requests.get(WIKI_URL, headers=WIKI_HEADERS, params=params, timeout=20)
            res.raise_for_status()
            query = res.json().get("query", {})
            norm_map = {n["from"]: n["to"] for n in query.get("normalized", [])}
            redir_map = {r["from"]: r["to"] for r in query.get("redirects", [])}
            page_map = {}
            for p in query.get("pages", []):
                if not p.get("missing") and p.get("extract"):
                    img_url = p.get("thumbnail", {}).get("source", "")
                    img_name = p.get("pageimage", "")
                    check_str = f"{img_url} {img_name}".lower()
                    if any(w in check_str for w in BAD_IMG_WORDS):
                        img_url, img_name = "", ""
                    page_map[p["title"]] = (p["extract"], img_url, img_name)
            for raw in chunk:
                t = norm_map.get(raw, raw)
                for _ in range(5):
                    t = redir_map.get(t, t)
                if t in page_map and len(page_map[t][0]) >= 150 and "曖昧さ回避" not in page_map[t][0][:150]:
                    found[raw] = (t, page_map[t][0], page_map[t][1], page_map[t][2])
                else:
                    failed.append(raw)
        except Exception as e:
            print(f"[Wiki Batch Error] {e}")
    return found, failed

def discover_related_topics(category_name: str, existing_titles: set, skip_titles: set, count_needed: int) -> list[str]:
    if not existing_titles:
        return []
    sample_titles = random.sample(list(existing_titles), min(6, len(existing_titles)))
    raw_links = set()
    try:
        res = requests.get(WIKI_URL, headers=WIKI_HEADERS, params={"action": "query", "format": "json", "formatversion": "2", "titles": "|".join(sample_titles), "prop": "links", "plnamespace": "0", "pllimit": "50"}, timeout=15)
        for p in res.json().get("query", {}).get("pages", []):
            for link in p.get("links", []):
                lt = link.get("title", "")
                if lt and lt not in existing_titles and lt not in skip_titles and not any(x in lt for x in ["年", "世紀", "一覧", "月", "日", "Category:"]):
                    raw_links.add(lt)
    except Exception:
        return []
    if not raw_links:
        return []
    candidates = random.sample(list(raw_links), min(70, len(raw_links)))
    target_num = min(30, max(10, count_needed * 2))
    prompt = f"以下のWikipedia記事タイトル候補から、「{category_name}」の美術検定（4級〜1級）の学習に役立つ有名な作品・作家・様式・技法・美術館を最大{target_num}個選んでください。\n候補: {', '.join(candidates)}"
    try:
        rate_limiter.wait()
        res = client.models.generate_content(model=MODEL_NAME, contents=prompt, config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=TopicList, temperature=0.25))
        return json.loads(res.text).get("topics", [])
    except Exception as e:
        print(f"[Discover Error] {e}")
        return []

def generate_quiz_bundle(category_name: str, wiki_title: str, wiki_text: str, img_name: str, num_questions: int) -> list[dict]:
    if img_name:
        img_rule = (
            f"【添付候補の画像ファイル名】{img_name}\n"
            "【図版判定の絶対ルール】\n"
            f"1. **人物記事の図版禁止**：参照記事タイトル「{wiki_title}」が**人物（画家・彫刻家・建築家・工芸家・評論家など）の記事である場合、Wikipediaのメイン画像は作品ではなく『本人の顔写真』になるため、全問必ず `use_image: false` にしてください。**\n"
            f"2. **作品・建築記事のみ許可**：「{wiki_title}」が**特定の作品名（絵画・彫刻・工芸品）または建築物・美術館名**の記事であり、かつ画像ファイル名「{img_name}」がその作品・建築物そのものの写真（例：Uffizi, Mona_Lisa, Hokusai, Horyuji, Parthenon 等）である場合のみ、第1問を `use_image: true` にしてください。\n"
            "3. `use_image: true` にする場合は「次の画像の建築物を設計した〜」「画像の作品を描いた画家と同時代に〜」のように表現し、問題文に作品名・建物名を書かないこと。"
        )
    else:
        img_rule = "【図版なし】この記事には適切な画像がないため、全問 `use_image: false` のテキスト問題にしてください。"
    prompt = f"""あなたは「美術検定」の過去問作成委員です。以下のWikipedia記事をもとに、**「公式過去問スタイルの本問（第1問）」＋「その周辺知識を問う類題2問（第2問・第3問）」**の計{num_questions}問を作成してください。

【出題分野】{category_name}
【参照記事タイトル】{wiki_title}
{img_rule}
【記事本文】
{wiki_text}

【作問・解説・類題セットの厳守ルール】
1. **第1問（公式過去問スタイル・4級または3級）**：
   - 1〜2文の短い問題文（35〜70字）。選択肢は単語・作品名・短い組み合わせ（20字以内）。
   - **解説（explanations）で周辺知識を補充**：4選択肢それぞれについて、正誤理由に加えて「制作年代・様式・同時代作家・関連技法・影響関係」などの周辺知識を45〜75字で分かりやすく書き込む。
2. **第2問（周辺知識の類題①・3級または2級）**：
   - 第1問の解説で補充した周辺知識（同時代の他作家との比較、様式の特徴、技法の共通点、所蔵館など）を切り口を変えて問う**類題**にする。選択肢は単語または25字以内の短いフレーズ。
3. **第3問（実践応用類題②・2級または1級）**：
   - 公式2級サンプル問題のような、制作背景・社会的背景・芸術運動の意義・展示や制度を問う応用**類題**。選択肢は単語または30〜45字程度の読みやすい1文。
4. **ネタバレ防止**：`use_image: false` の問題でも「{wiki_title}」自体を正解にする場合は問題文中にその語を含めない。"""
    for attempt in range(3):
        try:
            rate_limiter.wait()
            response = client.models.generate_content(model=MODEL_NAME, contents=prompt, config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=QuizBatch, temperature=0.35))
            data = json.loads(response.text)
            valid = [q for q in data.get("quizzes", []) if len(q.get("choices", [])) == 4 and len(q.get("explanations", [])) == 4]
            if valid:
                return valid
        except Exception as e:
            err_msg = str(e)
            if "404" in err_msg or "API_KEY_INVALID" in err_msg:
                raise RuntimeError(f"致命的APIエラー: {err_msg}") from e
            print(f"[Retry {attempt + 1}/3] {wiki_title}: {e}")
            time.sleep(6 * (attempt + 1))
    return []

def get_next_number(items: list) -> int:
    max_num = max((int(str(item.get("id", "")).split("-")[1]) for item in items if len(str(item.get("id", "")).split("-")) == 2 and str(item.get("id", "")).split("-")[1].isdigit()), default=0)
    return max_num + 1

def load_json(path: str, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default

def save_json(path: str, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def main():
    start_time = time.time()
    batch_size = max(120, int(os.environ.get("BATCH_SIZE") or "120"))
    reset_data = os.environ.get("RESET_DATA", "false").lower() == "true"
    os.makedirs("data", exist_ok=True)
    cat_items = {cat_id: load_json(f"data/{cat_id}.json", []) for cat_id in CATEGORY_META}
    skip_titles = set(load_json(SKIP_CACHE_PATH, []))
    current_total = sum(len(v) for v in cat_items.values())
    if reset_data or current_total <= 40:
        print(f"[Reset] 既存の問題データ（{current_total}問）をクリーンアップして新規作成します。")
        cat_items = {cat_id: [] for cat_id in CATEGORY_META}
        skip_titles = set()
        current_total = 0
    if current_total >= MAX_TOTAL_QUESTIONS:
        print(f"現在の問題数（{current_total}問）が上限目標（{MAX_TOTAL_QUESTIONS}問）に達しているため終了します。")
        return
    sorted_cats = sorted(CATEGORY_META.keys(), key=lambda c: len(cat_items[c]))
    per_cat_quota = max(21, batch_size // len(CATEGORY_META))
    total_added = 0
    for cat_id in sorted_cats:
        if time.time() - start_time > MAX_RUNTIME_SEC or current_total + total_added >= MAX_TOTAL_QUESTIONS:
            break
        meta, items = CATEGORY_META[cat_id], cat_items[cat_id]
        existing_titles = {item.get("wikiTitle") for item in items if item.get("wikiTitle")}
        next_num = get_next_number(items)
        articles_needed = max(7, (per_cat_quota + QUESTIONS_PER_ARTICLE - 1) // QUESTIONS_PER_ARTICLE)
        queue = [t for t in SEED_TOPICS.get(cat_id, []) if t not in existing_titles and t not in skip_titles]
        if len(queue) < articles_needed and existing_titles:
            for t in discover_related_topics(meta["name"], existing_titles, skip_titles, articles_needed - len(queue)):
                if t not in existing_titles and t not in skip_titles and t not in queue:
                    queue.append(t)
        target_titles = queue[:articles_needed + 3]
        wiki_map, failed_batch = fetch_wiki_batch(target_titles)
        skip_titles.update(failed_batch)
        valid_entries, seen_resolved = [], set(existing_titles)
        for raw_t in target_titles:
            if raw_t in wiki_map and wiki_map[raw_t][0] not in seen_resolved:
                valid_entries.append((raw_t, wiki_map[raw_t][0], wiki_map[raw_t][1], wiki_map[raw_t][2], wiki_map[raw_t][3]))
                seen_resolved.add(wiki_map[raw_t][0])
            if len(valid_entries) >= articles_needed:
                break
        print(f"=== {meta['name']} (現在{len(items)}問 / {len(valid_entries)}記事から作問) ===")
        if not valid_entries:
            save_json(f"data/{cat_id}.json", items)
            continue
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            future_to_entry = {}
            for raw_t, res_t, extract, img_url, img_name in valid_entries:
                n_q = QUESTIONS_PER_ARTICLE if len(extract) >= 500 else 1
                future_to_entry[executor.submit(generate_quiz_bundle, meta["name"], res_t, extract, img_name, n_q)] = (res_t, img_url, img_name)
            for future in as_completed(future_to_entry):
                res_t, img_url, img_name = future_to_entry[future]
                for quiz in future.result():
                    q_id = f"{meta['prefix']}-{next_num:02d}"
                    entry = {"id": q_id, "category": cat_id, "grade": quiz["grade"], "question": quiz["question"], "choices": quiz["choices"], "answer": quiz["answer"], "explanations": quiz["explanations"], "wikiTitle": res_t}
                    if img_url and quiz.get("use_image"):
                        entry["imageUrl"] = img_url
                    items.append(entry)
                    next_num += 1
                    total_added += 1
                    tag = f" [図版:{img_name[:20]}]" if "imageUrl" in entry else ""
                    print(f"  [Added] {q_id} ({quiz['grade']}){tag}: {res_t}")
        save_json(f"data/{cat_id}.json", items)
        save_json(SKIP_CACHE_PATH, sorted(skip_titles))
    print(f"\n完了！所要時間: {round(time.time() - start_time, 1)}秒 / 今回追加: {total_added}問（累計: {current_total + total_added}問）")

if __name__ == "__main__":
    main()
