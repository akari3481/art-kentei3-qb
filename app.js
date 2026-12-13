const CATEGORIES = [
  { id: "western",  file: "./data/western.json",  name: "西洋美術史",               sub: "原始美術〜1970年代の様式・作家・作品" },
  { id: "japanese", file: "./data/japanese.json", name: "日本美術史",               sub: "先史・古墳時代〜1970年代の絵画・彫刻" },
  { id: "modern",   file: "./data/modern.json",   name: "現代美術",                 sub: "1980年代以降の動向・現代アーティスト" },
  { id: "craft",    file: "./data/craft.json",    name: "工芸・デザイン・東洋",     sub: "西洋デザイン史・日本の工芸・東洋美術" },
  { id: "basics",   file: "./data/basics.json",   name: "美術の基本（技法・画材）", sub: "色彩・画材・絵画技法・版画・表装" },
  { id: "practice", file: "./data/practice.json", name: "実践問題（美術館・制度）", sub: "美術館史・博物館法・学芸員・鑑賞環境" }
];

const STORAGE_KEY = "art_qb_progress_v1";
const LETTERS = ["a", "b", "c", "d"];
const STATUS_META = {
  perfect: { symbol: "◎", label: "◎ カンペキ", color: "var(--perfect)" },
  correct: { symbol: "○", label: "○ 正解",     color: "var(--correct)" },
  review:  { symbol: "△", label: "△ 要復習",   color: "var(--review)" },
  wrong:   { symbol: "×", label: "× 不正解",   color: "var(--wrong)" },
  unseen:  { symbol: "未", label: "未演習",     color: "var(--unseen)" }
};

let ALL_QUESTIONS = [];
let selectedGrade = "ALL";
let store = loadStore();
let activeList = [];
let currentIndex = 0;
let selectedChoice = null;
let struckSet = new Set();
let isAnswered = false;
const wikiCache = {};

function loadStore() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : { status: {}, notes: {} };
  } catch {
    return { status: {}, notes: {} };
  }
}
function saveStore() {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(store)); } catch {}
}
function getStatus(qId) { return store.status[qId] || "unseen"; }

function getFilteredQuestions() {
  if (selectedGrade === "ALL") return ALL_QUESTIONS;
  return ALL_QUESTIONS.filter(q => q.grade === selectedGrade);
}

async function loadAllQuestions() {
  const loadingEl = document.getElementById("loadingBox");
  const errorEl = document.getElementById("errorBox");
  const dashEl = document.getElementById("dashboardContent");

  loadingEl.classList.remove("hidden");
  errorEl.classList.add("hidden");
  dashEl.classList.add("hidden");

  const loaded = [];
  const errors = [];

  await Promise.all(CATEGORIES.map(async (cat) => {
    try {
      const res = await fetch(cat.file, { cache: "no-cache" });
      if (!res.ok) {
        errors.push(`${cat.file} が見つかりません（HTTP ${res.status}）`);
        return;
      }
      const data = await res.json();
      if (!Array.isArray(data)) {
        errors.push(`${cat.file} のデータ形式が配列ではありません`);
        return;
      }
      data.forEach(item => {
        loaded.push({ ...item, category: item.category || cat.id });
      });
    } catch {
      errors.push(`${cat.file} のJSON書式に誤りがあります（カンマや括弧を確認してください）`);
    }
  }));

  const catOrder = Object.fromEntries(CATEGORIES.map((c, i) => [c.id, i]));
  loaded.sort((a, b) => (catOrder[a.category] ?? 99) - (catOrder[b.category] ?? 99));

  ALL_QUESTIONS = loaded;
  loadingEl.classList.add("hidden");

  if (errors.length > 0) {
    errorEl.innerHTML = `<strong>一部の問題データの読み込みに失敗しました：</strong><br>` + errors.map(e => `・${e}`).join("<br>");
    errorEl.classList.remove("hidden");
  }

  dashEl.classList.remove("hidden");
  renderHome();
}

function calcCounts(list) {
  const c = { perfect: 0, correct: 0, review: 0, wrong: 0, unseen: 0 };
  list.forEach(q => c[getStatus(q.id)]++);
  return c;
}
function renderBar(el, counts, total) {
  el.innerHTML = "";
  if (!total) return;
  ["perfect", "correct", "review", "wrong"].forEach(k => {
    if (counts[k] > 0) {
      const seg = document.createElement("div");
      seg.className = `bar-seg seg-${k}`;
      seg.style.width = `${(counts[k] / total) * 100}%`;
      el.appendChild(seg);
    }
  });
}

function renderHome() {
  document.getElementById("homeView").classList.remove("hidden");
  document.getElementById("quizView").classList.add("hidden");
  document.getElementById("bottomNav").classList.add("hidden");
  document.getElementById("backHomeBtn").classList.add("hidden");
  document.getElementById("headerTitle").textContent = "美術検定 QB演習";
  document.getElementById("headerProgress").textContent = `${ALL_QUESTIONS.length}問収録`;

  const pool = getFilteredQuestions();
  const total = pool.length;
  const c = calcCounts(pool);
  const done = total - c.unseen;
  const pct = total ? Math.round((done / total) * 100) : 0;

  document.getElementById("overallRate").textContent = `${done} / ${total}問（${pct}%）`;
  renderBar(document.getElementById("overallBar"), c, total);

  document.getElementById("overallLegend").innerHTML = `
    <span><i class="dot" style="background:var(--perfect)"></i>◎ ${c.perfect}</span>
    <span><i class="dot" style="background:var(--correct)"></i>○ ${c.correct}</span>
    <span><i class="dot" style="background:var(--review)"></i>△ ${c.review}</span>
    <span><i class="dot" style="background:var(--wrong)"></i>× ${c.wrong}</span>
    <span><i class="dot" style="background:var(--unseen)"></i>未 ${c.unseen}</span>
  `;

  document.getElementById("cntUnseen").textContent = `${c.unseen}問`;
  document.getElementById("cntReview").textContent = `${c.review + c.wrong}問`;
  document.getElementById("cntRandom").textContent = `最大${Math.min(20, total)}問`;

  const catListEl = document.getElementById("categoryList");
  catListEl.innerHTML = "";
  CATEGORIES.forEach(cat => {
    const qs = pool.filter(q => q.category === cat.id);
    const cc = calcCounts(qs);
    const item = document.createElement("div");
    item.className = "cat-item";
    item.innerHTML = `
      <div class="cat-top">
        <span class="cat-name">${cat.name}</span>
        <span class="cat-count">${qs.length - cc.unseen} / ${qs.length}問</span>
      </div>
      <div class="cat-sub">${cat.sub}</div>
      <div class="progress-bar cat-bar"></div>
    `;
    renderBar(item.querySelector(".cat-bar"), cc, qs.length);
    item.addEventListener("click", () => startQuiz(qs, cat.name));
    catListEl.appendChild(item);
  });
}

document.querySelectorAll(".grade-pill").forEach(pill => {
  pill.addEventListener("click", () => {
    selectedGrade = pill.dataset.grade;
    document.querySelectorAll(".grade-pill").forEach(p => p.classList.remove("active"));
    pill.classList.add("active");
    renderHome();
  });
});

function startQuiz(list, title) {
  if (!list.length) {
    alert("該当する問題がありません。");
    return;
  }
  activeList = list;
  currentIndex = 0;
  document.getElementById("homeView").classList.add("hidden");
  document.getElementById("quizView").classList.remove("hidden");
  document.getElementById("bottomNav").classList.remove("hidden");
  document.getElementById("backHomeBtn").classList.remove("hidden");
  document.getElementById("headerTitle").textContent = title;
  renderQuestion();
  window.scrollTo({ top: 0, behavior: "instant" });
}

function renderQuestion() {
  const q = activeList[currentIndex];
  const cat = CATEGORIES.find(c => c.id === q.category);
  selectedChoice = null;
  struckSet = new Set();
  isAnswered = false;

  document.getElementById("headerProgress").textContent = `${currentIndex + 1} / ${activeList.length}`;
  document.getElementById("qId").textContent = q.id;
  document.getElementById("qGrade").textContent = q.grade || "";
  document.getElementById("qCategory").textContent = cat ? cat.name : "";
  updateStatusPill(getStatus(q.id));
  document.getElementById("qText").textContent = q.question;

  const container = document.getElementById("choicesContainer");
  container.innerHTML = "";
  q.choices.forEach((text, idx) => {
    const row = document.createElement("div");
    row.className = "choice-row";

    const btn = document.createElement("button");
    btn.className = "choice-btn";
    btn.dataset.idx = idx;
    btn.innerHTML = `<span class="choice-letter">${LETTERS[idx]}</span><span></span>`;
    btn.querySelector("span:last-child").textContent = text;
    btn.addEventListener("click", () => {
      if (isAnswered) return;
      selectedChoice = idx;
      container.querySelectorAll(".choice-btn").forEach(b => b.classList.remove("selected"));
      btn.classList.add("selected");
      document.getElementById("checkBtn").disabled = false;
    });

    const strike = document.createElement("button");
    strike.className = "strike-btn";
    strike.title = "消去法（打ち消し線）";
    strike.textContent = "／";
    strike.addEventListener("click", () => {
      if (isAnswered) return;
      if (struckSet.has(idx)) {
        struckSet.delete(idx);
        btn.classList.remove("struck");
        strike.classList.remove("active");
      } else {
        struckSet.add(idx);
        btn.classList.add("struck");
        strike.classList.add("active");
      }
    });

    row.appendChild(btn);
    row.appendChild(strike);
    container.appendChild(row);
  });

  const checkBtn = document.getElementById("checkBtn");
  checkBtn.disabled = true;
  checkBtn.classList.remove("hidden");
  document.getElementById("explanationCard").classList.add("hidden");

  document.getElementById("prevBtn").disabled = currentIndex === 0;
  document.getElementById("nextBtn").textContent = currentIndex === activeList.length - 1 ? "演習終了" : "次へ →";
}

function updateStatusPill(status) {
  const pill = document.getElementById("qStatusPill");
  const m = STATUS_META[status] || STATUS_META.unseen;
  pill.textContent = m.label;
  pill.style.background = m.color;
}

document.getElementById("checkBtn").addEventListener("click", () => {
  if (selectedChoice === null || isAnswered) return;
  isAnswered = true;
  const q = activeList[currentIndex];
  const ok = selectedChoice === q.answer;

  document.querySelectorAll("#choicesContainer .choice-btn").forEach(btn => {
    const idx = Number(btn.dataset.idx);
    btn.classList.remove("selected");
    if (idx === q.answer) btn.classList.add("is-correct");
    else if (idx === selectedChoice && !ok) btn.classList.add("is-wrong");
  });
  document.getElementById("checkBtn").classList.add("hidden");

  setQuestionStatus(q.id, ok ? "correct" : "wrong");

  const banner = document.getElementById("resultBanner");
  banner.className = `result-banner ${ok ? "ok" : "ng"}`;
  banner.innerHTML = `<span>${ok ? "○ 正解！" : "× 不正解"}</span><span>正答：${LETTERS[q.answer]}</span>`;

  const expList = document.getElementById("expList");
  expList.innerHTML = "";
  q.explanations.forEach((text, idx) => {
    const li = document.createElement("li");
    const isAns = idx === q.answer;
    if (isAns) li.className = "correct-exp";
    const mark = document.createElement("span");
    mark.className = `exp-mark ${isAns ? "ok" : "ng"}`;
    mark.textContent = `${isAns ? "○" : "×"} ${LETTERS[idx]}.`;
    li.appendChild(mark);
    li.appendChild(document.createTextNode(`${q.choices[idx]}：${text}`));
    expList.appendChild(li);
  });

  document.getElementById("noteInput").value = store.notes[q.id] || "";
  document.getElementById("explanationCard").classList.remove("hidden");
  loadWikiInfo(q.wikiTitle);
});

function setQuestionStatus(qId, status) {
  store.status[qId] = status;
  saveStore();
  updateStatusPill(status);
  document.querySelectorAll(".eval-btn").forEach(btn => {
    btn.className = "eval-btn";
    if (btn.dataset.status === status) btn.classList.add(`active-${status}`);
  });
}

document.querySelectorAll(".eval-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    const q = activeList[currentIndex];
    setQuestionStatus(q.id, btn.dataset.status);
  });
});

document.getElementById("noteInput").addEventListener("input", (e) => {
  const q = activeList[currentIndex];
  store.notes[q.id] = e.target.value;
  saveStore();
});

async function loadWikiInfo(title) {
  const extractEl = document.getElementById("wikiExtract");
  const linkEl = document.getElementById("wikiLink");
  const thumbEl = document.getElementById("wikiThumb");

  thumbEl.classList.add("hidden");
  extractEl.textContent = "Wikipediaから概要を読み込み中...";
  linkEl.href = `https://ja.wikipedia.org/wiki/${encodeURIComponent(title)}`;
  linkEl.textContent = `Wikipedia「${title}」を読む →`;

  if (wikiCache[title]) {
    applyWikiData(wikiCache[title]);
    return;
  }

  try {
    const url = "https://ja.wikipedia.org/w/api.php?" + new URLSearchParams({
      action: "query",
      format: "json",
      formatversion: "2",
      origin: "*",
      redirects: "1",
      titles: title,
      prop: "extracts|pageimages|info",
      exintro: "1",
      explaintext: "1",
      exchars: "240",
      pithumbsize: "200",
      inprop: "url"
    });
    const res = await fetch(url);
    if (!res.ok) throw new Error();
    const data = await res.json();
    const page = data.query?.pages?.[0];
    if (!page || page.missing) throw new Error();

    const info = {
      extract: page.extract || "概要を取得できませんでした。",
      url: page.fullurl || `https://ja.wikipedia.org/wiki/${encodeURIComponent(title)}`,
      title: page.title || title,
      thumb: page.thumbnail?.source || null
    };
    wikiCache[title] = info;
    applyWikiData(info);
  } catch {
    extractEl.textContent = "オフラインまたは通信エラーのため概要を取得できませんでした。下のリンクから元記事を確認できます。";
  }
}

function applyWikiData(info) {
  const extractEl = document.getElementById("wikiExtract");
  const linkEl = document.getElementById("wikiLink");
  const thumbEl = document.getElementById("wikiThumb");
  extractEl.textContent = info.extract;
  linkEl.href = info.url;
  linkEl.textContent = `Wikipedia「${info.title}」を読む →`;
  if (info.thumb) {
    thumbEl.src = info.thumb;
    thumbEl.alt = info.title;
    thumbEl.classList.remove("hidden");
  } else {
    thumbEl.classList.add("hidden");
  }
}

document.getElementById("backHomeBtn").addEventListener("click", renderHome);
document.getElementById("prevBtn").addEventListener("click", () => {
  if (currentIndex > 0) {
    currentIndex--;
    renderQuestion();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
});
document.getElementById("nextBtn").addEventListener("click", () => {
  if (currentIndex < activeList.length - 1) {
    currentIndex++;
    renderQuestion();
    window.scrollTo({ top: 0, behavior: "smooth" });
  } else {
    renderHome();
  }
});

const modal = document.getElementById("listModal");
document.getElementById("listBtn").addEventListener("click", () => {
  const body = document.getElementById("modalListBody");
  document.getElementById("modalTitle").textContent = `演習リスト（全${activeList.length}問）`;
  body.innerHTML = "";
  const frag = document.createDocumentFragment();
  activeList.forEach((q, idx) => {
    const m = STATUS_META[getStatus(q.id)];
    const row = document.createElement("div");
    row.className = `modal-item ${idx === currentIndex ? "current" : ""}`;
    row.innerHTML = `<span>${idx + 1}. [${q.id}] ${q.question.slice(0, 22)}...</span><span style="font-weight:700;color:${m.color}">${m.symbol}</span>`;
    row.addEventListener("click", () => {
      currentIndex = idx;
      modal.classList.add("hidden");
      renderQuestion();
      window.scrollTo({ top: 0, behavior: "instant" });
    });
    frag.appendChild(row);
  });
  body.appendChild(frag);
  modal.classList.remove("hidden");
});
document.getElementById("closeModalBtn").addEventListener("click", () => modal.classList.add("hidden"));
modal.addEventListener("click", (e) => { if (e.target === modal) modal.classList.add("hidden"); });

document.getElementById("startUnseenBtn").addEventListener("click", () => {
  const pool = getFilteredQuestions();
  startQuiz(pool.filter(q => getStatus(q.id) === "unseen"), "未演習問題");
});
document.getElementById("startReviewBtn").addEventListener("click", () => {
  const pool = getFilteredQuestions();
  startQuiz(pool.filter(q => ["review", "wrong"].includes(getStatus(q.id))), "△・× 復習");
});
document.getElementById("startRandomBtn").addEventListener("click", () => {
  const pool = getFilteredQuestions();
  const shuffled = [...pool].sort(() => Math.random() - 0.5).slice(0, 20);
  startQuiz(shuffled, "ランダム演習（最大20問）");
});

document.getElementById("exportBtn").addEventListener("click", async () => {
  const text = JSON.stringify(store);
  try {
    await navigator.clipboard.writeText(text);
    alert("学習履歴をクリップボードにコピーしました。メモ帳などに貼り付けて保管できます。");
  } catch {
    prompt("以下の文字列をすべてコピーして保管してください：", text);
  }
});

document.getElementById("importBtn").addEventListener("click", () => {
  const raw = prompt("バックアップした学習履歴の文字列を貼り付けてください：");
  if (!raw) return;
  try {
    const parsed = JSON.parse(raw);
    if (parsed && typeof parsed.status === "object") {
      store = { status: parsed.status || {}, notes: parsed.notes || {} };
      saveStore();
      renderHome();
      alert("学習履歴を復元しました。");
    } else {
      alert("データ形式が正しくありません。");
    }
  } catch {
    alert("読み込みに失敗しました。文字列が途中で切れていないか確認してください。");
  }
});

document.getElementById("resetProgressBtn").addEventListener("click", () => {
  if (confirm("◎○△×の記録とマイノートをすべて初期化しますか？")) {
    store = { status: {}, notes: {} };
    saveStore();
    renderHome();
  }
});

loadAllQuestions();
