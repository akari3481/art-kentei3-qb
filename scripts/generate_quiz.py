import os, json, time, random, threading, requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

SCRIPT_VERSION = "v10.0"
MODEL_NAME = "gemini-3.5-flash-lite"
MAX_WORKERS = 5
MIN_API_INTERVAL = 0.8
MAX_RUNTIME_SEC = 330
QUESTIONS_PER_ARTICLE = 3
MAX_TOTAL_QUESTIONS = 1500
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
        "エジプト美術", "パルテノン神殿", "ミロのヴィーナス", "ラオコーン像", "ビザンティン美術", "ロマネスク", "ゴシック建築", "シャルトル大聖堂", "ジョット・ディ・ボンドーネ", "ルネサンス",
        "モナ・リザ", "最後の晩餐", "ヴィーナスの誕生", "アテネの学堂", "ダビデ像", "サンタ・マリア・デル・フィオーレ大聖堂", "マザッチョ", "ボッティチェリ", "レオナルド・ダ・ヴィンチ", "ミケランジェロ",
        "ラファエル・サンティ", "ティツィアーノ・ヴェチェッリオ", "ヤン・ファン・エイク", "ヒエロニムス・ボス", "ピーテル・ブリューゲル", "アルブレヒト・デューラー", "マニエリスム", "エル・グレコ", "バロック", "カラヴァッジオ",
        "ベルニーニ", "レンブラント・ファン・レイン", "夜警", "ヨハネス・フェルメール", "真珠の耳飾りの少女", "ディエゴ・ベラスケス", "ラス・メニーナス", "ピーテル・パウル・ルーベンス", "ヴァニタス", "イコン",
        "ロココ", "アントワーヌ・ヴァトー", "フランソワ・ブーシェ", "新古典主義", "ジャック＝ルイ・ダヴィッド", "ドミニク・アングル", "ロマン主義", "ウジェーヌ・ドラクロワ", "民衆を導く自由の女神", "フランシスコ・デ・ゴヤ",
        "裸のマハ", "ジョゼフ・マロード・ウィリアム・ターナー", "写実主義", "ギュスターヴ・クールベ", "バルビゾン派", "ジャン＝フランソワ・ミレー", "落穂拾い", "ラファエル前派", "エドゥアール・マネ", "印象派",
        "クロード・モネ", "印象・日の出", "睡蓮", "ピエール＝オーギュスト・ルノワール", "エドガー・ドガ", "ポスト印象派", "ポール・セザンヌ", "フィンセント・ファン・ゴッホ", "ひまわり", "星月夜",
        "ポール・ゴーギャン", "ジョルジュ・スーラ", "象徴主義", "グスタフ・クリムト", "接吻", "エドヴァルド・ムンク", "叫び", "オーギュスト・ロダン", "フォーヴィスム", "アンリ・マティス",
        "キュビスム", "パブロ・ピカソ", "ゲルニカ", "表現主義", "ワシリー・カンディンスキー", "青騎士", "未来派", "ダダイスム", "シュルレアリスム", "サルバドール・ダリ", "エコール・ド・パリ", "頽廃芸術展"
    ],
    "japanese": [
        "縄文土器", "弥生土器", "銅鐸", "埴輪", "装飾古墳", "法隆寺", "法隆寺金堂壁画", "薬師寺", "東大寺", "阿修羅像",
        "唐招提寺", "正倉院", "密教美術", "曼荼羅", "平等院鳳凰堂", "浄土教美術", "大和絵", "源氏物語絵巻", "鳥獣人物戯画", "伴大納言絵巻",
        "信貴山縁起", "平家納経", "運慶", "快慶", "金剛力士像", "寄木造", "頂相", "春日権現験記絵", "一遍上人絵伝", "水墨画",
        "雪舟", "枯山水", "龍安寺", "狩野派", "狩野永徳", "唐獅子図屏風", "長谷川等伯", "松林図屏風", "海北友松", "洛中洛外図",
        "姫路城", "桂離宮", "日光東照宮", "南蛮美術", "琳派", "本阿弥光悦", "俵屋宗達", "風神雷神図屏風", "尾形光琳", "燕子花図屏風",
        "紅白梅図屏風", "酒井抱一", "文人画", "池大雅", "与謝蕪村", "伊藤若冲", "動植綵絵", "曽我蕭白", "長沢芦雪", "円山応挙",
        "浮世絵", "菱川師宣", "見返り美人図", "鈴木春信", "喜多川歌麿", "東洲斎写楽", "葛飾北斎", "富嶽三十六景", "歌川広重", "東海道五十三次",
        "司馬江漢", "お雇い外国人", "アントニオ・フォンタネージ", "ジョサイア・コンドル", "フェノロサ", "岡倉天心", "狩野芳崖", "橋本雅邦", "横山大観", "菱田春草",
        "黒田清輝", "浅井忠", "青木繁", "岸田劉生", "藤田嗣治", "国吉康雄", "林忠正", "佐伯祐三", "竹久夢二", "前田青邨"
    ],
    "modern": [
        "マルセル・デュシャン", "泉 (デュシャン)", "レディメイド", "コンスタンティン・ブランクーシ", "ピエト・モンドリアン", "抽象表現主義", "ジャクソン・ポロック", "マーク・ロスコ", "バーネット・ニューマン", "ウィレム・デ・クーニング",
        "イヴ・クライン", "ルチオ・フォンタナ", "ポップアート", "アンディ・ウォーホル", "ロイ・リキテンスタイン", "リチャード・ハミルトン", "ジャスパー・ジョーンズ", "ロバート・ラウシェンバーグ", "ネオダダ", "ミニマリズム",
        "ドナルド・ジャッド", "ソル・ルウィット", "コンセプチュアル・アート", "ジョセフ・コスース", "ランド・アート", "ロバート・スミッソン", "クリストとジャンヌ＝クロード", "アルテ・ポーヴェラ", "ヨーゼフ・ボイス", "フルクサス",
        "ナム・ジュン・パイク", "ハプニング", "パフォーマンス・アート", "インスタレーション", "サイトスペシフィック・アート", "メディアアート", "ゲルハルト・リヒター", "アンゼルム・キーファー", "シンディ・シャーマン", "バーバラ・クルーガー",
        "ジェフ・クーンズ", "ダミアン・ハースト", "オラファー・エリアソン", "アニッシュ・カプーア", "バンクシー", "キース・ヘリング", "ジャン＝ミシェル・バスキア", "アール・ブリュット", "草間彌生", "岡本太郎",
        "具体美術協会", "吉原治良", "もの派", "李禹煥", "菅木志雄", "関根伸夫", "赤瀬川原平", "横尾忠則", "森村泰昌", "杉本博司",
        "宮島達男", "奈良美智", "村上隆", "会田誠", "塩田千春", "名和晃平", "チームラボ", "ヤノベケンジ", "束芋", "内藤礼"
    ],
    "craft": [
        "アーツ・アンド・クラフツ運動", "ウィリアム・モリス", "アール・ヌーヴォー", "アルフォンス・ミュシャ", "エミール・ガレ", "ルネ・ラリック", "アントニ・ガウディ", "アール・デコ", "クライスラー・ビルディング", "バウハウス",
        "ヴァルター・グロピウス", "ミース・ファン・デル・ローエ", "ル・コルビュジエ", "デ・ステイル", "ヘリット・リートフェルト", "ロシア構成主義", "チャールズ・イームズ", "フランク・ロイド・ライト", "イサム・ノグチ", "インダストリアルデザイン",
        "タイポグラフィ", "ポスター芸術", "民藝運動", "柳宗悦", "濱田庄司", "河井寛次郎", "バーナード・リーチ", "芹沢銈介", "北大路魯山人", "富本憲吉",
        "蒔絵", "螺鈿", "輪島塗", "友禅", "西陣織", "有田焼", "伊万里焼", "九谷焼", "備前焼", "萩焼",
        "志野焼", "織部焼", "楽焼", "唐津焼", "人間国宝", "ガンダーラ美術", "アジャンター石窟群", "敦煌莫高窟", "雲崗石窟", "龍門石窟",
        "青銅器", "唐三彩", "青磁", "白磁", "景徳鎮", "宋元画", "高麗青磁", "朝鮮白磁", "アンコール・ワット", "イスラーム美術"
    ],
    "basics": [
        "テンペラ", "フレスコ", "油彩", "水彩", "グワッシュ", "パステル", "木炭", "岩絵具", "胡粉", "膠",
        "プルシアン・ブルー", "ラピスラズリ", "和紙", "絹本", "紙本", "カンヴァス", "木版画", "錦絵", "浮世絵の技法", "リトグラフ",
        "シルクスクリーン", "エッチング", "ドライポイント", "メゾチント", "アクアチント", "エングレーヴィング", "線遠近法", "空気遠近法", "スフマート", "キアロスクーロ",
        "短縮法", "トロンプ・ルイユ", "黄金比", "補色", "三原色", "色相環", "明度", "彩度", "コラージュ", "パピエ・コレ",
        "フロッタージュ", "デカルコマニー", "オートマティスム", "ドリッピング", "レリーフ", "鋳造", "乾漆造", "塑像", "表装", "掛軸",
        "屏風", "襖絵", "巻子本", "モザイク", "ステンドグラス", "写真術", "ダゲレオタイプ", "カメラ・オブスクラ", "ペンティメント", "文化財の修復"
    ],
    "practice": [
        "ルーヴル美術館", "オルセー美術館", "ポンピドゥー・センター", "大英博物館", "ナショナル・ギャラリー", "テート・モダン", "メトロポリタン美術館", "ニューヨーク近代美術館", "グッゲンハイム美術館", "ウフィツィ美術館",
        "プラド美術館", "エルミタージュ美術館", "アムステルダム国立美術館", "東京国立博物館", "京都国立博物館", "奈良国立博物館", "九州国立博物館", "国立西洋美術館", "東京国立近代美術館", "国立新美術館",
        "東京都現代美術館", "森美術館", "金沢21世紀美術館", "地中美術館", "大原美術館", "足立美術館", "サントリー美術館", "根津美術館", "学芸員", "キュレーター",
        "博物館法", "文化財保護法", "国宝", "重要文化財", "登録有形文化財", "無形文化財", "世界遺産", "ホワイトキューブ", "サロン・ド・パリ", "落選展",
        "ヴェネツィア・ビエンナーレ", "ドクメンタ", "瀬戸内国際芸術祭", "越後妻有アートトリエンナーレ", "あいちトリエンナーレ", "パブリックアート", "著作権", "パブリックドメイン", "対話型鑑賞", "ミュージアム・エデュケーション"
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
    topics: list[str] = Field(description="美術検定の公式出題範囲に含まれるWikipedia日本語版の正確な記事タイトルのリスト")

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
WIKI_HEADERS = {"User-Agent": "BijutsuKenteiQuizBot/10.0 (OfficialScopeAndShuffle)"}

BAD_IMG_WORDS = [".svg", "icon", "logo", "flag_of", "commons-", "map", "location", "signature", "grave", "tomb", "plaque", "eskolak", "escuela", "street", "station", "portrait"]

def fetch_wiki_batch(titles: list[str]) -> tuple[dict[str, tuple[str, str, str, str]], list[str]]:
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

def discover_related_topics(category_name: str, seed_pool: list[str], existing_titles: set, skip_titles: set, count_needed: int) -> list[str]:
    base_titles = list(existing_titles) if existing_titles else seed_pool
    if not base_titles:
        return []
    sample_titles = random.sample(base_titles, min(6, len(base_titles)))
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
    target_num = min(25, max(8, count_needed * 2))
    prompt = f"以下のWikipedia記事タイトル候補から、美術検定公式テキストの出題範囲「{category_name}」の周辺知識として重要な作品・作家・流派・技法・美術館を最大{target_num}個選んでください。\n候補: {', '.join(candidates)}"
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
            f"2. **作品・建築記事のみ許可**：「{wiki_title}」が**特定の作品名（絵画・彫刻・工芸品）または建築物・美術館名**の記事であり、かつ画像ファイル名「{img_name}」がその作品・建築物そのものの写真である場合のみ、第1問を `use_image: true` にしてください。\n"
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
    print(f"=== [Script {SCRIPT_VERSION}] 追記専用モード / 目標追加数: 約{batch_size}問 ===")
    os.makedirs("data", exist_ok=True)
    cat_items = {cat_id: load_json(f"data/{cat_id}.json", []) for cat_id in CATEGORY_META}
    skip_titles = set(load_json(SKIP_CACHE_PATH, []))
    current_total = sum(len(v) for v in cat_items.values())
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
        avail_seeds = [t for t in SEED_TOPICS.get(cat_id, []) if t not in existing_titles and t not in skip_titles]
        random.shuffle(avail_seeds)
        related = discover_related_topics(meta["name"], SEED_TOPICS.get(cat_id, []), existing_titles, skip_titles, 4)
        queue = avail_seeds[:max(5, articles_needed - 2)] + [t for t in related if t not in avail_seeds] + avail_seeds[max(5, articles_needed - 2):]
        target_titles = queue[:articles_needed + 4]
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
            continue
        new_batch = []
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            future_to_entry = {}
            for raw_t, res_t, extract, img_url, img_name in valid_entries:
                n_q = QUESTIONS_PER_ARTICLE if len(extract) >= 500 else 1
                future_to_entry[executor.submit(generate_quiz_bundle, meta["name"], res_t, extract, img_name, n_q)] = (res_t, img_url, img_name)
            for future in as_completed(future_to_entry):
                res_t, img_url, img_name = future_to_entry[future]
                for quiz in future.result():
                    entry = {"category": cat_id, "grade": quiz["grade"], "question": quiz["question"], "choices": quiz["choices"], "answer": quiz["answer"], "explanations": quiz["explanations"], "wikiTitle": res_t}
                    if img_url and quiz.get("use_image"):
                        entry["imageUrl"] = img_url
                    new_batch.append((entry, img_name))
        random.shuffle(new_batch)
        for entry, img_name in new_batch:
            q_id = f"{meta['prefix']}-{next_num:02d}"
            ordered_entry = {"id": q_id, **entry}
            items.append(ordered_entry)
            next_num += 1
            total_added += 1
            tag = f" [図版:{img_name[:18]}]" if "imageUrl" in ordered_entry else ""
            print(f"  [Added] {q_id} ({ordered_entry['grade']}){tag}: {ordered_entry['wikiTitle']}")
        save_json(f"data/{cat_id}.json", items)
        save_json(SKIP_CACHE_PATH, sorted(skip_titles))
    print(f"\n完了！所要時間: {round(time.time() - start_time, 1)}秒 / 今回追加: {total_added}問（累計: {current_total + total_added}問）")

if __name__ == "__main__":
    main()
