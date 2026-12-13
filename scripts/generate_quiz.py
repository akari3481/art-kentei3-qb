import os
import json
import time
import random
import threading
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

# ==========================================
# 高速量産パラメータ設定
# ==========================================
MAX_WORKERS = 5            # 同時並列数
MIN_API_INTERVAL = 1.0     # APIリクエスト最小間隔（秒）
MAX_RUNTIME_SEC = 270      # 4分30秒で安全に打ち切り・保存
QUESTIONS_PER_ARTICLE = 3  # 1記事から一度に生成する問題数（切り口・級を分散）
MAX_TOTAL_QUESTIONS = 1200 # この問題数に達したら自動停止
SKIP_CACHE_PATH = "data/skip_titles.json"

CATEGORY_META = {
    "western":  {"prefix": "W", "name": "西洋美術史（古代〜1970年代の様式・作家・作品・建築・図像学・美術理論）"},
    "japanese": {"prefix": "J", "name": "日本美術史（縄文〜近代の絵画・彫刻・建築・仏教美術・流派・美学）"},
    "modern":   {"prefix": "M", "name": "現代美術（1980年代以降の国際動向・現代作家・新表現・批評理論）"},
    "craft":    {"prefix": "C", "name": "工芸・デザイン・東洋美術（近代デザイン史・伝統工芸・建築・アジア美術）"},
    "basics":   {"prefix": "B", "name": "美術の基本（絵画技法・版画・写真史・色彩理論・保存修復・素材科学）"},
    "practice": {"prefix": "P", "name": "実践問題（美術館史・博物館法・文化財保護法・展示論・キュレーション）"},
}

QUESTION_ANGLES = [
    "【社会・歴史・パトロン背景】様式・作品が生まれた歴史的・社会的背景、パトロン（王侯・教会・市民・国家）や思想との関わり",
    "【隣接ジャンルとの越境】建築空間との統合、写真術や技術革新の影響、デザイン運動や工芸との境界変容",
    "【素材・技法・保存修復の科学】支持体・顔料・媒剤・焼成・版種の物理化学的特性、制作工程の差、保存修復の課題と倫理",
    "【流通・展示・法制度・美術館学】サロンや国際展の役割、コレクション形成史、展示空間の思想、博物館法・文化財保護法・著作権・来歴",
    "【比較美術史・受容史・図像学】先行様式や同時代作家との決定的差異、東西文化の相互受容（ジャポニスム・仏教伝播等）、図像解釈"
]

SEED_TOPICS = {
    "western": [
        "ラスコー洞窟", "パルテノン神殿", "パンテオン", "ラオコーン像", "ビザンティン美術",
        "サン・ヴィターレ聖堂", "ロマネスク", "ゴシック建築", "シャルトル大聖堂", "ジョット・ディ・ボンドーネ",
        "ヤン・ファン・エイク", "ボッティチェッリ", "ラファエル・サンティ", "ティツィアーノ・ヴェチェッリオ", "ピーテル・ブリューゲル",
        "カラヴァッジオ", "レンブラント・ファン・レイン", "ヨハネス・フェルメール", "ディエゴ・ベラスケス", "ピーテル・パウル・ルーベンス",
        "ヴェルサイユ宮殿", "ニコラ・プッサン", "アントワーヌ・ヴァトー", "ジャック＝ルイ・ダヴィッド", "ウジェーヌ・ドラクロワ",
        "フランシスコ・デ・ゴヤ", "ギュスターヴ・クールベ", "エドゥアール・マネ", "ピエール＝オーギュスト・ルノワール", "エドガー・ドガ",
        "ポール・セザンヌ", "フィンセント・ファン・ゴッホ", "ポール・ゴーギャン", "ジョルジュ・スーラ", "アンリ・マティス",
        "パブロ・ピカソ", "ワシリー・カンディンスキー", "ピエト・モンドリアン", "サルバドール・ダリ", "ラファエル前派",
        "イコノロジー", "イコノグラフィー", "エルヴィン・パノフスキー", "アビ・ヴァールブルク", "ハインリヒ・ヴェルフリン",
        "アロイス・リーグル", "ジョルジョ・ヴァザーリ", "ヨハン・ヨアヒム・ヴィンケルマン", "崇高", "ピクチャレスク",
        "ミメーシス", "ジャポニスム", "ヴァニタス", "メメント・モリ", "受胎告知",
        "メディチ家", "王立絵画彫刻アカデミー", "バロック", "ロココ", "象徴主義"
    ],
    "japanese": [
        "縄文土器", "銅鐸", "法隆寺", "薬師寺", "東大寺",
        "阿修羅像", "鳥獣人物戯画", "源氏物語絵巻", "運慶", "快慶",
        "雪舟", "狩野正信", "狩野永徳", "長谷川等伯", "狩野探幽",
        "本阿弥光悦", "尾形光琳", "酒井抱一", "伊藤若冲", "与謝蕪村",
        "円山応挙", "曾我蕭白", "池大雅", "鈴木春信", "喜多川歌麿",
        "東洲斎写楽", "歌川広重", "歌川国芳", "渡辺崋山", "高橋由一",
        "黒田清輝", "青木繁", "横山大観", "菱田春草", "岸田劉生",
        "萬鉄五郎", "桂離宮", "日光東照宮", "曼荼羅", "来迎図",
        "絵巻物", "琳派", "狩野派", "南画", "浮世絵",
        "岡倉天心", "アーネスト・フェノロサ", "九鬼周造", "わび・さび", "幽玄",
        "高松塚古墳壁画", "正倉院", "文部省美術展覧会"
    ],
    "modern": [
        "マルセル・デュシャン", "アンディ・ウォーホル", "ロイ・リキテンスタイン", "ジャクソン・ポロック", "マーク・ロスコ",
        "イヴ・クライン", "ヨーゼフ・ボイス", "ナム・ジュン・パイク", "ドナルド・ジャッド", "ソル・ルウィット",
        "クリストとジャンヌ＝クロード", "ゲルハルト・リヒター", "アンゼルム・キーファー", "シンディ・シャーマン", "ジェフ・クーンズ",
        "ダミアン・ハースト", "オラファー・エリアソン", "アイ・ウェイウェイ", "草間彌生", "具体美術協会",
        "白髪一雄", "田中敦子", "もの派", "李禹煥", "関根伸夫",
        "赤瀬川原平", "横尾忠則", "森村泰昌", "杉本博司", "宮島達男",
        "奈良美智", "会田誠", "塩田千春", "名和晃平", "チームラボ",
        "クレメント・グリーンバーグ", "ロザリンド・クラウス", "アヴァンギャルド", "キッチュ", "ポストモダニズム",
        "アプロプリエーション", "サイトスペシフィック・アート", "リレーショナル・アート", "コンセプチュアル・アート", "ミニマリズム",
        "ランド・アート", "アルテ・ポーヴェラ", "フルクサス", "ネオ・ダダ", "ビデオ・アート",
        "メディアアート", "ハプニング", "パフォーマンス・アート"
    ],
    "craft": [
        "アーツ・アンド・クラフツ運動", "アール・ヌーヴォー", "アール・デコ", "バウハウス", "デ・ステイル",
        "ロシア構成主義", "ウィリアム・モリス", "アルフォンス・ミュシャ", "エミール・ガレ", "ル・コルビュジエ",
        "チャールズ・イームズ", "ヴァルター・グロピウス", "ミース・ファン・デル・ローエ", "フランク・ロイド・ライト", "民藝運動",
        "柳宗悦", "濱田庄司", "河井寛次郎", "バーナード・リーチ", "北大路魯山人",
        "蒔絵", "螺鈿", "友禅", "西陣織", "有田焼",
        "九谷焼", "備前焼", "志野焼", "織部焼", "楽焼",
        "ガンダーラ美術", "マトゥラー美術", "敦煌莫高窟", "龍門石窟", "雲崗石窟",
        "青磁", "白磁", "景徳鎮", "高麗青磁", "ムガル絵画",
        "文人画", "アウトサイダー・アート", "アール・ブリュット", "インダストリアルデザイン", "タイポグラフィ"
    ],
    "basics": [
        "テンペラ", "油彩", "水彩", "パステル", "木炭",
        "岩絵具", "膠", "和紙", "絹本", "紙本",
        "リトグラフ", "シルクスクリーン", "ドライポイント", "メゾチント", "アクアチント",
        "エッチング", "木版画", "線遠近法", "空気遠近法", "黄金比",
        "白銀比", "補色", "キアロスクーロ", "スフマート", "短縮法",
        "トロンプ・ルイユ", "コラージュ", "フロッタージュ", "デカルコマニー", "ドリッピング",
        "レディメイド", "インスタレーション", "表装", "屏風", "フレスコ",
        "モザイク", "ステンドグラス", "保存科学", "文化財科学", "ペンティメント",
        "エンカウスティック", "顔料", "カンヴァス", "ミクストメディア", "写真術",
        "ダゲレオタイプ", "カメラ・オブスクラ", "絵具", "額縁", "鋳造"
    ],
    "practice": [
        "ルーヴル美術館", "大英博物館", "メトロポリタン美術館", "ニューヨーク近代美術館", "ポンピドゥー・センター",
        "オルセー美術館", "ウフィツィ美術館", "プラド美術館", "エルミタージュ美術館", "テート・モダン",
        "グッゲンハイム美術館", "東京国立博物館", "京都国立博物館", "奈良国立博物館", "国立西洋美術館",
        "東京国立近代美術館", "国立新美術館", "東京都現代美術館", "森美術館", "金沢21世紀美術館",
        "地中美術館", "大原美術館", "足立美術館", "博物館法", "文化財保護法",
        "国宝", "重要文化財", "無形文化財", "世界遺産", "学芸員",
        "キュレーター", "ホワイトキューブ", "ヴェネツィア・ビエンナーレ", "ドクメンタ", "瀬戸内国際芸術祭",
        "越後妻有アートトリエンナーレ", "修復", "著作権", "ヴンダーカンマー", "サロン・ド・パリ",
        "落選展", "パブリックアート", "来歴", "美術評論家", "アトリエ"
    ]
}

class QuizItem(BaseModel):
    grade: str = Field(description="「4級」「3級」「2級」「1級」のいずれか1つ")
    question: str = Field(description="4択の問題文。記事タイトル自体が正解になる場合は問題文中にその単語を含めない")
    choices: list[str] = Field(description="4つの選択肢（必ず4要素）")
    answer: int = Field(description="正解のインデックス番号（0〜3）")
    explanations: list[str] = Field(description="4つの選択肢それぞれの解説文（必ず4要素）")

class QuizBatch(BaseModel):
    quizzes: list[QuizItem] = Field(description="切り口と難易度が互いに異なる4択問題のリスト")

class TopicList(BaseModel):
    topics: list[str] = Field(description="美術検定に出題されうるWikipedia日本語版の正確な記事タイトルのリスト")

class RateLimiter:
    def __init__(self, min_interval: float):
        self.min_interval = min_interval
        self.lock = threading.Lock()
        self.last_call = 0.0

    def wait(self):
        with self.lock:
            now = time.monotonic()
            wait_time = self.last_call + self.min_interval - now
            if wait_time > 0:
                time.sleep(wait_time)
            self.last_call = time.monotonic()

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
rate_limiter = RateLimiter(MIN_API_INTERVAL)
WIKI_URL = "https://ja.wikipedia.org/w/api.php"
WIKI_HEADERS = {"User-Agent": "BijutsuKenteiQuizBot/5.0 (GitHub Actions MultiBatch)"}

def fetch_wiki_batch(titles: list[str]) -> tuple[dict[str, tuple[str, str]], list[str]]:
    found = {}
    failed = []
    for i in range(0, len(titles), 20):
        chunk = titles[i:i + 20]
        params = {
            "action": "query",
            "format": "json",
            "formatversion": "2",
            "redirects": "1",
            "titles": "|".join(chunk),
            "prop": "extracts",
            "explaintext": "1",
            "exchars": "3500",
        }
        try:
            res = requests.get(WIKI_URL, headers=WIKI_HEADERS, params=params, timeout=20)
            res.raise_for_status()
            query = res.json().get("query", {})

            norm_map = {n["from"]: n["to"] for n in query.get("normalized", [])}
            redir_map = {r["from"]: r["to"] for r in query.get("redirects", [])}
            page_map = {}
            for p in query.get("pages", []):
                if not p.get("missing") and p.get("extract"):
                    page_map[p["title"]] = p["extract"]

            for raw in chunk:
                t = norm_map.get(raw, raw)
                for _ in range(5):
                    if t in redir_map:
                        t = redir_map[t]
                    else:
                        break
                extract = page_map.get(t, "")
                if len(extract) >= 150 and "曖昧さ回避" not in extract[:150]:
                    found[raw] = (t, extract)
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
        res = requests.get(WIKI_URL, headers=WIKI_HEADERS, params={
            "action": "query", "format": "json", "formatversion": "2",
            "titles": "|".join(sample_titles), "prop": "links", "plnamespace": "0", "pllimit": "50"
        }, timeout=15)
        for p in res.json().get("query", {}).get("pages", []):
            for link in p.get("links", []):
                lt = link.get("title", "")
                if (lt and lt not in existing_titles and lt not in skip_titles
                        and not any(x in lt for x in ["年", "世紀", "一覧", "月", "日", "Category:"])):
                    raw_links.add(lt)
    except Exception:
        return []

    if not raw_links:
        return []

    candidates = random.sample(list(raw_links), min(70, len(raw_links)))
    target_num = min(30, max(10, count_needed * 2))
    prompt = f"""
以下のWikipedia記事タイトル候補から、「{category_name}」の美術検定（1級〜4級）の学習範囲を広げる項目を最大{target_num}個選んでください。
単なる作家名の羅列に偏らず、美術様式・芸術運動・思想・美学理論・図像学・建築・写真史・デザイン・工芸技法・画材・保存修復・美術館制度・パトロン史などの周辺知識を優先的に抽出してください。
候補: {", ".join(candidates)}
"""
    try:
        rate_limiter.wait()
        res = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=TopicList,
                temperature=0.25,
            ),
        )
        return json.loads(res.text).get("topics", [])
    except Exception as e:
        print(f"[Discover Error] {e}")
        return []

def generate_quiz_bundle(category_name: str, wiki_title: str, wiki_text: str, angles: list[str], num_questions: int) -> list[dict]:
    """1記事から切り口・級が異なる複数問を1回のAPI呼び出しで一括生成"""
    angles_text = "\n".join([f"- 第{i+1}問の切り口：{a}" for i, a in enumerate(angles)])
    prompt = f"""
あなたは美術検定（1級〜4級）の作問委員です。
以下のWikipedia日本語版の記事本文を根拠に、**切り口と難易度が互いに異なる4択問題を{num_questions}問まとめて**作成してください（記事が短く{num_questions}問作れない場合は作れる分だけで可）。

【出題分野】{category_name}
【参照記事タイトル】{wiki_title}
【各問の重点
