import os, json, time, random, threading, requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

SCRIPT_VERSION = "v14.0"
MODEL_NAME = "gemini-3.5-flash-lite"
MAX_WORKERS = 3
MIN_API_INTERVAL = 0.8
MIN_WIKI_INTERVAL = 0.35
MAX_RUNTIME_SEC = 330
ARTICLES_PER_CALL = 4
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

VISUAL_ARTWORK_SOURCES = {
    # 西洋美術史
    "パルテノン神殿": ("commons", "Parthenon Athens Acropolis", "アテネのパルテノン神殿"),
    "ミロのヴィーナス": ("commons", "Venus de Milo Louvre", "彫刻《ミロのヴィーナス》"),
    "ラオコーン像": ("commons", "Laocoon and His Sons Vatican", "彫刻《ラオコーン像》"),
    "シャルトル大聖堂": ("commons", "Chartres Cathedral facade", "シャルトル大聖堂"),
    "モナ・リザ": ("commons", "Mona Lisa Leonardo da Vinci", "レオナルド・ダ・ヴィンチ《モナ・リザ》"),
    "最後の晩餐": ("commons", "The Last Supper Leonardo da Vinci", "レオナルド・ダ・ヴィンチ《最後の晩餐》"),
    "ヴィーナスの誕生": ("commons", "The Birth of Venus Botticelli", "サンドロ・ボッティチェリ《ヴィーナスの誕生》"),
    "アテネの学堂": ("commons", "The School of Athens Raphael", "ラファエロ《アテネの学堂》"),
    "ダビデ像": ("commons", "Michelangelo's David Florence", "ミケランジェロ《ダビデ像》"),
    "サンタ・マリア・デル・フィオーレ大聖堂": ("commons", "Florence Cathedral Duomo Brunelleschi", "サンタ・マリア・デル・フィオーレ大聖堂"),
    "夜警": ("commons", "The Night Watch Rembrandt", "レンブラント《夜警》"),
    "真珠の耳飾りの少女": ("commons", "Girl with a Pearl Earring Vermeer", "ヨハネス・フェルメール《真珠の耳飾りの少女》"),
    "ラス・メニーナス": ("commons", "Las Meninas Velazquez", "ディエゴ・ベラスケス《ラス・メニーナス》"),
    "民衆を導く自由の女神": ("commons", "Liberty Leading the People Delacroix", "ウジェーヌ・ドラクロワ《民衆を導く自由の女神》"),
    "裸のマハ": ("commons", "La maja desnuda Goya", "フランシスコ・デ・ゴヤ《裸のマハ》"),
    "落穂拾い": ("commons", "Des glaneuses Jean-Francois Millet", "ジャン＝フランソワ・ミレー《落穂拾い》"),
    "印象・日の出": ("commons", "Impression, soleil levant Monet", "クロード・モネ《印象・日の出》"),
    "睡蓮": ("aic", "Water Lilies Claude Monet", "クロード・モネ《睡蓮》"),
    "ひまわり": ("met", "Sunflowers Vincent van Gogh", "フィンセント・ファン・ゴッホ《ひまわり》"),
    "星月夜": ("commons", "The Starry Night Van Gogh", "フィンセント・ファン・ゴッホ《星月夜》"),
    "接吻": ("commons", "The Kiss Gustav Klimt", "グスタフ・クリムト《接吻》"),
    "叫び": ("commons", "The Scream Edvard Munch", "エドヴァルド・ムンク《叫び》"),
    # 日本美術史
    "縄文土器": ("commons", "Flame-style Jomon pottery", "火焔型土器（縄文土器）"),
    "銅鐸": ("met", "Dotaku bell Japan", "弥生時代の銅鐸"),
    "埴輪": ("met", "Haniwa warrior Japan", "古墳時代の埴輪"),
    "法隆寺": ("commons", "Horyu-ji Kondo Five-storied Pagoda", "法隆寺（金堂・五重塔）"),
    "薬師寺": ("commons", "Yakushi-ji East Pagoda Nara", "薬師寺東塔"),
    "東大寺": ("commons", "Todai-ji Daibutsuden Nara", "東大寺大仏殿"),
    "阿修羅像": ("commons", "Ashura statue Kofukuji", "興福寺《阿修羅像》"),
    "唐招提寺": ("commons", "Toshodai-ji Kondo Nara", "唐招提寺金堂"),
    "平等院鳳凰堂": ("commons", "Byodo-in Phoenix Hall Uji", "平等院鳳凰堂"),
    "源氏物語絵巻": ("commons", "Genji Monogatari Emaki", "国宝《源氏物語絵巻》"),
    "鳥獣人物戯画": ("commons", "Choju-jinbutsu-giga", "国宝《鳥獣人物戯画》"),
    "伴大納言絵巻": ("commons", "Ban Dainagon Ekotoba", "国宝《伴大納言絵巻》"),
    "金剛力士像": ("commons", "Nio guardian Todaiji", "東大寺南大門《金剛力士像》"),
    "龍安寺": ("commons", "Ryoan-ji rock garden Kyoto", "龍安寺方丈庭園（枯山水）"),
    "唐獅子図屏風": ("commons", "Chinese Lions Kano Eitoku", "狩野永徳《唐獅子図屏風》"),
    "松林図屏風": ("commons", "Pine Trees screen Hasegawa Tohaku", "長谷川等伯《松林図屏風》"),
    "姫路城": ("commons", "Himeji Castle keep", "姫路城"),
    "桂離宮": ("commons", "Katsura Imperial Villa Gepparo", "桂離宮"),
    "日光東照宮": ("commons", "Nikko Toshogu Yomeimon", "日光東照宮陽明門"),
    "風神雷神図屏風": ("commons", "Wind God and Thunder God Tawaraya Sotatsu", "俵屋宗達《風神雷神図屏風》"),
    "燕子花図屏風": ("met", "Irises Ogata Korin", "尾形光琳《燕子花図》"),
    "紅白梅図屏風": ("commons", "Red and White Plum Blossoms Ogata Korin", "尾形光琳《紅白梅図屏風》"),
    "動植綵絵": ("commons", "Doshoku Sai-e Ito Jakuchu", "伊藤若冲《動植綵絵》"),
    "見返り美人図": ("commons", "Beauty Looking Back Hishikawa Moronobu", "菱川師宣《見返り美人図》"),
    "富嶽三十六景": ("met", "Under the Wave off Kanagawa Hokusai", "葛飾北斎《富嶽三十六景 神奈川沖浪裏》"),
    "東海道五十三次": ("met", "Fifty-three Stations of the Tokaido Hiroshige", "歌川広重《東海道五十三次》"),
    # 工芸・デザイン・東洋美術
    "クライスラー・ビルディング": ("commons", "Chrysler Building New York spire", "クライスラー・ビルディング"),
    "アジャンター石窟群": ("commons", "Ajanta Caves Maharashtra", "アジャンター石窟群"),
    "敦煌莫高窟": ("commons", "Mogao Caves Dunhuang", "敦煌莫高窟"),
    "雲崗石窟": ("commons", "Yungang Grottoes Buddha", "雲崗石窟"),
    "龍門石窟": ("commons", "Longmen Grottoes Vairocana", "龍門石窟"),
    "アンコール・ワット": ("commons", "Angkor Wat Cambodia", "アンコール・ワット"),
    "唐三彩": ("met", "Sancai horse Tang dynasty", "唐三彩の陶器"),
    "青磁": ("met", "Celadon vase Longquan", "青磁の陶磁器"),
    "高麗青磁": ("met", "Goryeo celadon inlaid", "高麗青磁"),
    # 実践問題（美術館建築）
    "ルーヴル美術館": ("commons", "Louvre Pyramid Paris", "ルーヴル美術館"),
    "オルセー美術館": ("commons", "Musee d'Orsay Paris exterior", "オルセー美術館"),
    "ポンピドゥー・センター": ("commons", "Centre Georges Pompidou Paris", "ポンピドゥー・センター"),
    "大英博物館": ("commons", "British Museum facade London", "大英博物館"),
    "ナショナル・ギャラリー": ("commons", "National Gallery London Trafalgar", "ロンドン・ナショナル・ギャラリー"),
    "テート・モダン": ("commons", "Tate Modern London Bankside", "テート・モダン"),
    "メトロポリタン美術館": ("commons", "Metropolitan Museum of Art Fifth Avenue", "メトロポリタン美術館"),
    "グッゲンハイム美術館": ("commons", "Solomon R. Guggenheim Museum Wright", "ソロモン・R・グッゲンハイム美術館"),
    "ウフィツィ美術館": ("commons", "Uffizi Gallery Florence courtyard", "ウフィツィ美術館"),
    "プラド美術館": ("commons", "Museo del Prado Madrid", "プラド美術館"),
    "エルミタージュ美術館": ("commons", "Winter Palace Hermitage Saint Petersburg", "エルミタージュ美術館"),
    "アムステルダム国立美術館": ("commons", "Rijksmuseum Amsterdam", "アムステルダム国立美術館"),
    "東京国立博物館": ("commons", "Tokyo National Museum Honkan", "東京国立博物館本館"),
    "京都国立博物館": ("commons", "Kyoto National Museum Meiji Kotokan", "京都国立博物館"),
    "奈良国立博物館": ("commons", "Nara National Museum", "奈良国立博物館"),
    "国立西洋美術館": ("commons", "National Museum of Western Art Tokyo", "国立西洋美術館本館"),
    "国立新美術館": ("commons", "The National Art Center Tokyo", "国立新美術館"),
    "金沢21世紀美術館": ("commons", "21st Century Museum of Contemporary Art Kanazawa", "金沢21世紀美術館"),
    "大原美術館": ("commons", "Ohara Museum of Art Kurashiki", "大原美術館"),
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
    source_title: str = Field(description="根拠とした参照記事のタイトル（入力された記事タイトルと完全一致させる）")
    grade: str = Field(description="「4級」「3級」「2級」「1級」のいずれか1つ")
    use_image: bool = Field(description="【図版あり記事】の最初の1問のみTrue、それ以外は必ずFalse")
    question: str = Field(description="美術検定の過去問らしい1〜2文の簡潔な問題文")
    choices: list[str] = Field(description="4つの選択肢（4・3級は単語や短い組み合わせ、2級は単語または45字以内の簡潔な1文。必ず4要素）")
    answer: int = Field(description="正解のインデックス番号（0〜3）")
    explanations: list[str] = Field(description="4つの選択肢それぞれの正誤理由＋周辺知識を補充する解説文（必ず4要素）")

class MultiArticleQuizBatch(BaseModel):
    quizzes: list[QuizItem] = Field(description="渡された複数記事それぞれから3問ずつ作成した問題のリスト")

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
gemini_limiter = RateLimiter(MIN_API_INTERVAL)
wiki_limiter = RateLimiter(MIN_WIKI_INTERVAL)
HTTP_HEADERS = {"User-Agent": "BijutsuKenteiQuizBot/14.0 (RateLimitedOpenAccess)"}
JA_WIKI_URL = "https://ja.wikipedia.org/w/api.php"
COMMONS_URL = "https://commons.wikimedia.org/w/api.php"
MET_SEARCH_URL = "https://collectionapi.metmuseum.org/public/collection/v1/search"
MET_OBJ_URL = "https://collectionapi.metmuseum.org/public/collection/v1/objects"
AIC_SEARCH_URL = "https://api.artic.edu/api/v1/artworks/search"

BAD_FILE_WORDS = [".svg", ".pdf", ".tif", "icon", "logo", "flag_of", "map", "location", "signature", "grave", "tomb", "plaque", "stamp", "coin", "plan", "diagram", "portrait"]

def safe_get(url: str, params: dict | None = None, timeout: int = 15):
    for attempt in range(2):
        wiki_limiter.wait()
        try:
            res = requests.get(url, headers=HTTP_HEADERS, params=params, timeout=timeout)
            if res.status_code in (429, 503):
                print(f"[HTTP {res.status_code}] 待機して再試行します: {url}")
                time.sleep(3 * (attempt + 1))
                continue
            res.raise_for_status()
            return res
        except Exception as e:
            if attempt == 1:
                print(f"[HTTP Error] {e}")
            time.sleep(1.5)
    return None

def fetch_commons_image(query: str) -> tuple[str, str]:
    params = {
        "action": "query", "format": "json", "formatversion": "2",
        "generator": "search", "gsrsearch": f"filetype:bitmap {query}",
        "gsrnamespace": "6", "gsrlimit": "6",
        "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": "640"
    }
    res = safe_get(COMMONS_URL, params=params)
    if not res:
        return "", ""
    pages = sorted(res.json().get("query", {}).get("pages", []), key=lambda x: x.get("index", 999))
    for p in pages:
        title_l = p.get("title", "").lower()
        if any(w in title_l for w in BAD_FILE_WORDS):
            continue
        ii_list = p.get("imageinfo", [])
        if not ii_list:
            continue
        ii = ii_list[0]
        thumb = ii.get("thumburl") or ii.get("url", "")
        lic = ii.get("extmetadata", {}).get("LicenseShortName", {}).get("value", "").lower()
        if thumb and (not lic or any(k in lic for k in ["public domain", "pd", "cc"])):
            return thumb, "Wikimedia Commons"
    return "", ""

def fetch_met_image(query: str) -> tuple[str, str]:
    res = safe_get(MET_SEARCH_URL, params={"q": query, "isPublicDomain": "true", "hasImages": "true"})
    if res:
        obj_ids = (res.json().get("objectIDs") or [])[:3]
        for oid in obj_ids:
            obj_res = safe_get(f"{MET_OBJ_URL}/{oid}", timeout=12)
            if obj_res:
                data = obj_res.json()
                if data.get("isPublicDomain") and data.get("primaryImageSmall"):
                    return data["primaryImageSmall"], "The Metropolitan Museum of Art (Public Domain)"
    return fetch_commons_image(query)

def fetch_aic_image(query: str) -> tuple[str, str]:
    params = {"q": query, "query[term][is_public_domain]": "true", "fields": "id,title,is_public_domain,image_id", "limit": "5"}
    res = safe_get(AIC_SEARCH_URL, params=params)
    if res:
        for item in res.json().get("data", []):
            if item.get("is_public_domain") and item.get("image_id"):
                return f"https://www.artic.edu/iiif/2/{item['image_id']}/full/843,/0/default.jpg", "Art Institute of Chicago (Public Domain)"
    return fetch_commons_image(query)

def fetch_verified_artwork_image(raw_title: str, resolved_title: str) -> tuple[str, str, str]:
    spec = VISUAL_ARTWORK_SOURCES.get(raw_title) or VISUAL_ARTWORK_SOURCES.get(resolved_title)
    if not spec:
        return "", "", ""
    source_type, query, caption = spec
    if source_type == "met":
        img_url, credit = fetch_met_image(query)
    elif source_type == "aic":
        img_url, credit = fetch_aic_image(query)
    else:
        img_url, credit = fetch_commons_image(query)
    return (img_url, credit, caption) if img_url else ("", "", "")

def fetch_single_article_and_image(raw_title: str) -> tuple[str, tuple | None]:
    params = {"action": "query", "format": "json", "formatversion": "2", "redirects": "1", "titles": raw_title, "prop": "extracts", "explaintext": "1", "exchars": "2200"}
    res = safe_get(JA_WIKI_URL, params=params)
    if not res:
        return ("error", None)
    pages = res.json().get("query", {}).get("pages", [])
    if not pages:
        return ("missing", None)
    p = pages[0]
    extract = p.get("extract", "")
    if p.get("missing") or len(extract) < 150 or "曖昧さ回避" in extract[:150]:
        return ("missing", None)
    resolved_title = p["title"]
    img_url, img_credit, img_caption = fetch_verified_artwork_image(raw_title, resolved_title)
    return ("ok", (raw_title, resolved_title, extract, img_url, img_credit, img_caption))

def fetch_articles_parallel(titles: list[str], needed: int, existing_titles: set) -> tuple[list[tuple], list[str]]:
    valid, missing_list, seen = [], [], set(existing_titles)
    for i in range(0, len(titles), 6):
        if len(valid) >= needed:
            break
        chunk = titles[i:i + 6]
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
            results = dict(zip(chunk, ex.map(fetch_single_article_and_image, chunk)))
        for raw_t in chunk:
            status, item = results.get(raw_t, ("error", None))
            if status == "ok" and item:
                if item[1] not in seen and len(valid) < needed:
                    valid.append(item)
                    seen.add(item[1])
            elif status == "missing":
                missing_list.append(raw_t)
    return valid, missing_list

def pick_stratified(pool: list[str], count: int) -> list[str]:
    if len(pool) <= count:
        res = list(pool)
        random.shuffle(res)
        return res
    step = len(pool) / count
    picked = []
    for i in range(count):
        s, e = int(i * step), max(int(i * step) + 1, int((i + 1) * step))
        picked.append(random.choice(pool[s:e]))
    rest = [t for t in pool if t not in picked]
    random.shuffle(rest)
    random.shuffle(picked)
    return picked + rest

def discover_related_topics(category_name: str, seed_pool: list[str], existing_titles: set, skip_titles: set, count_needed: int) -> list[str]:
    base_titles = list(existing_titles) if existing_titles else seed_pool
    if not base_titles:
        return []
    sample_titles = random.sample(base_titles, min(5, len(base_titles)))
    res = safe_get(JA_WIKI_URL, params={"action": "query", "format": "json", "formatversion": "2", "titles": "|".join(sample_titles), "prop": "links", "plnamespace": "0", "pllimit": "50"})
    if not res:
        return []
    raw_links = set()
    for p in res.json().get("query", {}).get("pages", []):
        for link in p.get("links", []):
            lt = link.get("title", "")
            if lt and lt not in existing_titles and lt not in skip_titles and not any(x in lt for x in ["年", "世紀", "一覧", "月", "日", "Category:"]):
                raw_links.add(lt)
    if not raw_links:
        return []
    candidates = random.sample(list(raw_links), min(60, len(raw_links)))
    target_num = min(15, max(6, count_needed * 2))
    prompt = f"以下のWikipedia記事タイトル候補から、美術検定公式テキストの出題範囲「{category_name}」の重要な作品・作家・流派・技法・美術館を最大{target_num}個選んでください（映画・小説・無関係な人物は除外）。\n候補: {', '.join(candidates)}"
    try:
        gemini_limiter.wait()
        g_res = client.models.generate_content(model=MODEL_NAME, contents=prompt, config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=TopicList, temperature=0.25))
        return json.loads(g_res.text).get("topics", [])
    except Exception as e:
        print(f"[Discover Error] {e}")
        return []

def generate_multi_article_bundle(category_name: str, entries: list[tuple[str, str, str, str, str, str]]) -> list[dict]:
    articles_text = []
    for idx, (_, res_t, extract, img_url, img_credit, img_caption) in enumerate(entries, 1):
        if img_url:
            img_status = f"【図版あり記事（1問目のみ use_image: true 可 / 取得画像: {img_caption} / 出典: {img_credit}）】"
        else:
            img_status = "【テキスト専用記事（全問 use_image: false 必須）】"
        articles_text.append(f"=== 記事{idx}：{res_t} {img_status} ===\n{extract[:1800]}")
    joined_articles = "\n\n".join(articles_text)
    total_q = len(entries) * QUESTIONS_PER_ARTICLE

    prompt = f"""あなたは「美術検定」の過去問作成委員です。以下の{len(entries)}つのWikipedia記事を同時に参照し、**各記事から3問ずつ（計{total_q}問）**の4択問題を作成してください。

【出題分野】{category_name}
{joined_articles}

【複数記事参照＆公式過去問フォーマットの厳守ルール】
1. **各記事から3問セット（計{total_q}問）**：
   - すべての問題で `source_title` に根拠とした記事タイトルを正確に入れること。
   - **各記事の1問目（4級または3級）**：公式過去問スタイルの短文問題（35〜70字）。選択肢は単語・作品名・短い組み合わせ（20字以内）。【図版あり記事】の1問目のみ `use_image: true` にし、「次の画像の作品を描いた画家として正しいものはどれか。」「画像の建築物の様式として正しいものはどれか。」のように図版を見て答える問題にする（問題文に作品名・建物名・作者名を書かない）。
   - **各記事の2問目（3級または2級・周辺知識の類題①）**：解説で補う周辺知識（同時代作家との比較、様式の特徴、技法の共通点、複数記事の要素を組み合わせた「作家と作品」の組み合わせなど）を問う類題。`use_image: false`。
   - **各記事の3問目（2級または1級・実践応用類題②）**：制作背景・社会的背景・芸術運動の意義・展示や制度を問う応用類題。選択肢は単語または30〜45字程度の読みやすい1文。`use_image: false`。
2. **解説（explanations）で周辺知識を補充**：4選択肢それぞれの正誤理由に加え、制作年代・様式・同時代作家・関連技法などの周辺知識を45〜75字で解説する。
3. **ネタバレ防止**：テキスト問題でも `source_title` 自体を正解にする場合は問題文中にその語を含めない。"""

    for attempt in range(3):
        try:
            gemini_limiter.wait()
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=MultiArticleQuizBatch,
                    temperature=0.35
                )
            )
            data = json.loads(response.text)
            valid = [q for q in data.get("quizzes", []) if len(q.get("choices", [])) == 4 and len(q.get("explanations", [])) == 4]
            if valid:
                return valid
        except Exception as e:
            err_msg = str(e)
            if "404" in err_msg or "API_KEY_INVALID" in err_msg:
                raise RuntimeError(f"致命的APIエラー: {err_msg}") from e
            print(f"[Retry {attempt + 1}/3] Multi-batch: {e}")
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
    all_seed_set = {t for ts in SEED_TOPICS.values() for t in ts}

    if reset_data:
        print(f"=== [Script {SCRIPT_VERSION}] データリセット実行 → 新規作成（目標: 約{batch_size}問） ===")
        cat_items = {cat_id: [] for cat_id in CATEGORY_META}
        skip_titles = set()
    else:
        print(f"=== [Script {SCRIPT_VERSION}] 追記モード（目標: 約{batch_size}問） ===")
        cat_items = {cat_id: load_json(f"data/{cat_id}.json", []) for cat_id in CATEGORY_META}
        raw_skips = set(load_json(SKIP_CACHE_PATH, []))
        skip_titles = {t for t in raw_skips if t not in all_seed_set}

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
        queue = pick_stratified(avail_seeds, articles_needed)
        if len(queue) < articles_needed + 3:
            related = discover_related_topics(meta["name"], SEED_TOPICS.get(cat_id, []), existing_titles, skip_titles, articles_needed)
            queue += [t for t in related if t not in queue]

        valid_entries, missing_batch = fetch_articles_parallel(queue[:articles_needed + 5], articles_needed, existing_titles)
        skip_titles.update(missing_batch)
        print(f"=== {meta['name']} (現在{len(items)}問 / {len(valid_entries)}記事を{ARTICLES_PER_CALL}記事ずつ一括作問) ===")
        if not valid_entries:
            save_json(f"data/{cat_id}.json", items)
            continue

        entry_lookup = {res_t: (img_url, img_credit) for _, res_t, _, img_url, img_credit, _ in valid_entries}
        chunks = [valid_entries[i:i + ARTICLES_PER_CALL] for i in range(0, len(valid_entries), ARTICLES_PER_CALL)]
        new_batch = []

        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = [executor.submit(generate_multi_article_bundle, meta["name"], ch) for ch in chunks]
            for future in as_completed(futures):
                for quiz in future.result():
                    src_t = quiz.get("source_title", "")
                    if src_t not in entry_lookup:
                        matched = [k for k in entry_lookup if k in src_t or src_t in k]
                        src_t = matched[0] if matched else valid_entries[0][1]
                    img_url, img_credit = entry_lookup.get(src_t, ("", ""))
                    q_text = quiz["question"]
                    use_img = bool(img_url and quiz.get("use_image"))
                    if not use_img and any(w in q_text for w in ["画像の", "右図", "下図", "写真の"]):
                        continue
                    entry = {
                        "category": cat_id,
                        "grade": quiz["grade"],
                        "question": q_text,
                        "choices": quiz["choices"],
                        "answer": quiz["answer"],
                        "explanations": quiz["explanations"],
                        "wikiTitle": src_t
                    }
                    if use_img:
                        entry["imageUrl"] = img_url
                        entry["imageSource"] = img_credit
                    new_batch.append((entry, img_credit))

        random.shuffle(new_batch)
        for entry, img_credit in new_batch:
            q_id = f"{meta['prefix']}-{next_num:02d}"
            ordered_entry = {"id": q_id, **entry}
            items.append(ordered_entry)
            next_num += 1
            total_added += 1
            tag = f" [図版:{img_credit[:18]}]" if "imageUrl" in ordered_entry else ""
            print(f"  [Added] {q_id} ({ordered_entry['grade']}){tag}: {ordered_entry['wikiTitle']}")

        save_json(f"data/{cat_id}.json", items)
        save_json(SKIP_CACHE_PATH, sorted(skip_titles))

    print(f"\n完了！所要時間: {round(time.time() - start_time, 1)}秒 / 今回追加: {total_added}問（累計: {current_total + total_added}問）")

if __name__ == "__main__":
    main()
