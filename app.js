const CATEGORIES = [
  { id: "western",  file: "./data/western.json",  name: "西洋美術史",               sub: "原始美術〜1970年代の様式・作家・作品" },
  { id: "japanese", file: "./data/japanese.json", name: "日本美術史",               sub: "先史・古墳時代〜1970年代の絵画・彫刻" },
  { id: "modern",   file: "./data/modern.json",   name: "現代美術",                 sub: "1980年代以降の動向・現代アーティスト" },
  { id: "craft",    file: "./data/craft.json",    name: "工芸・デザイン・東洋",     sub: "西洋デザイン史・日本の工芸・東洋美術" },
  { id: "basics",   file: "./data/basics.json",   name: "美術の基本（技法・画材）", sub: "色彩・画材・絵画技法・版画・表装" },
  { id: "practice", file: "./data/practice.json", name: "実践問題（美術館・制度）", sub: "美術館史・博物館法・学芸員・鑑賞環境" }
];

const SHORT_NAMES = {
  western: "西洋美術史",
  japanese: "日本美術史",
  modern: "現代美術",
  craft: "工芸・デザイン・東洋",
  basics: "美術の基本",
  practice: "実践問題"
};

const REPO_ISSUES_URL = "https://github.com/akari3481/art-kentei3-qb/issues/new";
const STORAGE_KEY = "art_qb_progress_v1";
const HIDDEN_STATE_KEY = "art_qb_hidden_v1";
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
let { hiddenIds, hiddenImageIds } = loadHiddenState();
let activeList = [];
let currentIndex = 0;
let selectedChoice = null;
let struckSet = new Set();
let isAnswered = false;
let currentSearchHits = [];
const wikiCache = {};

const on = (id, ev, fn) => document.getElementById(id)?.addEventListener(ev, fn);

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

function loadHiddenState() {
  try {
    const raw = localStorage.getItem(HIDDEN_STATE_KEY);
    const parsed = raw ? JSON.parse(raw) : {};
    return {
      hiddenIds: new Set(Array.isArray(parsed.questions) ? parsed.questions : []),
      hiddenImageIds: new Set(Array.isArray(parsed.images) ? parsed.images : [])
    };
  } catch {
    return { hiddenIds: new Set(), hiddenImageIds: new Set() };
  }
}
function saveHiddenState() {
  try {
    localStorage.setItem(HIDDEN_STATE_KEY, JSON.stringify({
      questions: [...hiddenIds],
      images: [...hiddenImageIds]
    }));
  } catch {}
}

function openGitHubReport(q, reason) {
  const payload = {
    id: q.id,
    category: q.category,
    wikiTitle: q.wikiTitle || "",
    question: q.question,
    imageUrl: q.imageUrl || "",
    reason: reason
  };
  const title = encodeURIComponent(`[REPORT] ${q.id} (${q.wikiTitle || "無題"})`);
  const body = encodeURIComponent(
    `### 不備報告\n` +
    `- **問題ID**: ${payload.id}\n` +
    `- **カテゴリ**: ${payload.category}\n` +
    `- **記事タイトル**: ${payload.wikiTitle}\n` +
    `- **報告理由**: ${payload.reason}\n\n` +
    "```json\n" + JSON.stringify(payload, null, 2) + "\n```"
  );
  window.open(`${REPO_ISSUES_URL}?title=${title}&body=${body}`, "_blank", "noopener,noreferrer");
}

function getStatus(qId) { return store.status[qId] || "unseen"; }

function getFilteredQuestions() {
  const visible = ALL_QUESTIONS.filter(q => !hiddenIds.has(q.id));
  if (selectedGrade === "ALL") return visible;
  return visible.filter(q => q.grade === selectedGrade);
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
  if (!el) return;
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
  document.getElementById("homeView")?.classList.remove("hidden");
  document.getElementById("quizView")?.classList.add("hidden");
  document.getElementById("bottomNav")?.classList.add("hidden");
  document.getElementById("backHomeBtn")?.classList.add("hidden");
  document.getElementById("headerTitle").textContent = "美術検定 QB演習";

  const visibleCount = ALL_QUESTIONS.filter(q => !hiddenIds.has(q.id)).length;
  document.getElementById("headerProgress").textContent = `${visibleCount}問収録`;

  const totalHidden = hiddenIds.size + hiddenImageIds.size;
  const restoreBtn = document.getElementById("restoreHiddenBtn");
  if (restoreBtn) {
    if (totalHidden > 0) {
      restoreBtn.textContent = `非表示を解除（${totalHidden}件）`;
      restoreBtn.classList.remove("hidden");
    } else {
      restoreBtn.classList.add("hidden");
    }
  }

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

  renderStatsView(pool);
  handleSearchInput();
}

document.querySelectorAll(".grade-pill").forEach(pill => {
  pill.addEventListener("click", () => {
    selectedGrade = pill.dataset.grade;
    document.querySelectorAll(".grade-pill").forEach(p => p.classList.remove("active"));
    pill.classList.add("active");
    renderHome();
  });
});

function openLightbox(src) {
  const box = document.getElementById("imageLightbox");
  const img = document.getElementById("lightboxImg");
  if (!box || !img || !src) return;
  img.src = src;
  box.classList.remove("hidden");
}

function closeLightbox() {
  const box = document.getElementById("imageLightbox");
  const img = document.getElementById("lightboxImg");
  box?.classList.add("hidden");
  if (img) img.src = "";
}

on("imageLightbox", "click", closeLightbox);
on("closeLightboxBtn", "click", closeLightbox);
on("qFigureBox", "click", () => {
  const src = document.getElementById("qFigureImg")?.src;
  if (src) openLightbox(src);
});
on("wikiThumb", "click", () => {
  const src = document.getElementById("wikiThumb")?.src;
  if (src) openLightbox(src);
});

on("reportImageBtn", "click", (e) => {
  e.stopPropagation();
  const q = activeList[currentIndex];
  if (!q) return;
  if (!confirm(`問題 [${q.id}] の画像不備をGitHubへ報告し、この画像の表示をオフにしますか？`)) return;
  hiddenImageIds.add(q.id);
  saveHiddenState();
  document.getElementById("qFigureBox")?.classList.add("hidden");
  document.getElementById("qVisualBadge")?.classList.add("hidden");
  openGitHubReport(q, "画像が作品・建物と無関係");
});

on("reportQuizBtn", "click", () => {
  const q = activeList[currentIndex];
  if (!q) return;
  const reason = document.getElementById("reportReasonSelect")?.value || "問題文・選択肢・解説の内容不備";
  hiddenIds.add(q.id);
  saveHiddenState();
  openGitHubReport(q, reason);

  activeList.splice(currentIndex, 1);
  if (activeList.length === 0) {
    renderHome();
  } else {
    if (currentIndex >= activeList.length) currentIndex = activeList.length - 1;
    renderQuestion();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
});

on("restoreHiddenBtn", "click", () => {
  if (confirm("非表示にした問題と画像をすべて再表示しますか？")) {
    hiddenIds.clear();
    hiddenImageIds.clear();
    saveHiddenState();
    renderHome();
  }
});

function startQuiz(list, title, initialIndex = 0) {
  if (!list.length) {
    alert("該当する問題がありません。");
    return;
  }
  activeList = [...list];
  currentIndex = initialIndex;
  document.getElementById("homeView")?.classList.add("hidden");
  document.getElementById("quizView")?.classList.remove("hidden");
  document.getElementById("bottomNav")?.classList.remove("hidden");
  document.getElementById("backHomeBtn")?.classList.remove("hidden");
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

  // 図版プレビュー窓の制御
  const figBox = document.getElementById("qFigureBox");
  const figImg = document.getElementById("qFigureImg");
  const visualBadge = document.getElementById("qVisualBadge");
  const showImage = Boolean(q.imageUrl && !hiddenImageIds.has(q.id));
  if (showImage && figBox && figImg) {
    figImg.onerror = () => {
      figBox.classList.add("hidden");
      visualBadge?.classList.add("hidden");
    };
    figImg.src = q.imageUrl;
    figBox.classList.remove("hidden");
    visualBadge?.classList.remove("hidden");
  } else {
    if (figImg) figImg.src = "";
    figBox?.classList.add("hidden");
    visualBadge?.classList.add("hidden");
  }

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
  document.getElementById("explanationCard")?.classList.add("hidden");

  document.getElementById("prevBtn").disabled = currentIndex === 0;
  document.getElementById("nextBtn").textContent = currentIndex === activeList.length - 1 ? "演習終了" : "次へ →";
}

function updateStatusPill(status) {
  const pill = document.getElementById("qStatusPill");
  if (!pill) return;
  const m = STATUS_META[status] || STATUS_META.unseen;
  pill.textContent = m.label;
  pill.style.background = m.color;
}

on("checkBtn", "click", () => {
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
  document.getElementById("checkBtn")?.classList.add("hidden");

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
  const reasonSelect = document.getElementById("reportReasonSelect");
  if (reasonSelect) reasonSelect.selectedIndex = 0;

  document.getElementById("explanationCard")?.classList.remove("hidden");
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

on("noteInput", "input", (e) => {
  const q = activeList[currentIndex];
  store.notes[q.id] = e.target.value;
  saveStore();
});

async function loadWikiInfo(title) {
  const extractEl = document.getElementById("wikiExtract");
  const linkEl = document.getElementById("wikiLink");
  const thumbEl = document.getElementById("wikiThumb");

  thumbEl?.classList.add("hidden");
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
      pithumbsize: "400",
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
  if (info.thumb && thumbEl) {
    thumbEl.src = info.thumb;
    thumbEl.alt = info.title;
    thumbEl.classList.remove("hidden");
  } else {
    thumbEl?.classList.add("hidden");
  }
}

on("backHomeBtn", "click", renderHome);
on("prevBtn", "click", () => {
  if (currentIndex > 0) {
    currentIndex--;
    renderQuestion();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
});
on("nextBtn", "click", () => {
  if (currentIndex < activeList.length - 1) {
    currentIndex++;
    renderQuestion();
    window.scrollTo({ top: 0, behavior: "smooth" });
  } else {
    renderHome();
  }
});

const modal = document.getElementById("listModal");
on("listBtn", "click", () => {
  const body = document.getElementById("modalListBody");
  document.getElementById("modalTitle").textContent = `演習リスト（全${activeList.length}問）`;
  body.innerHTML = "";
  const frag = document.createDocumentFragment();
  activeList.forEach((q, idx) => {
    const m = STATUS_META[getStatus(q.id)];
    const row = document.createElement("div");
    row.className = `modal-item ${idx === currentIndex ? "current" : ""}`;
    const imgMark = (q.imageUrl && !hiddenImageIds.has(q.id)) ? " [図版]" : "";
    row.innerHTML = `<span>${idx + 1}. [${q.id}]${imgMark} ${q.question.slice(0, 20)}...</span><span style="font-weight:700;color:${m.color}">${m.symbol}</span>`;
    row.addEventListener("click", () => {
      currentIndex = idx;
      modal?.classList.add("hidden");
      renderQuestion();
      window.scrollTo({ top: 0, behavior: "instant" });
    });
    frag.appendChild(row);
  });
  body.appendChild(frag);
  modal?.classList.remove("hidden");
});
on("closeModalBtn", "click", () => modal?.classList.add("hidden"));
modal?.addEventListener("click", (e) => { if (e.target === modal) modal.classList.add("hidden"); });

on("startUnseenBtn", "click", () => {
  const pool = getFilteredQuestions();
  startQuiz(pool.filter(q => getStatus(q.id) === "unseen"), "未演習問題");
});
on("startReviewBtn", "click", () => {
  const pool = getFilteredQuestions();
  startQuiz(pool.filter(q => ["review", "wrong"].includes(getStatus(q.id))), "△・× 復習");
});
on("startRandomBtn", "click", () => {
  const pool = getFilteredQuestions();
  const shuffled = [...pool].sort(() => Math.random() - 0.5).slice(0, 20);
  startQuiz(shuffled, "ランダム演習（最大20問）");
});

on("exportBtn", "click", async () => {
  const text = JSON.stringify(store);
  try {
    await navigator.clipboard.writeText(text);
    alert("学習履歴をクリップボードにコピーしました。メモ帳などに貼り付けて保管できます。");
  } catch {
    prompt("以下の文字列をすべてコピーして保管してください：", text);
  }
});

on("importBtn", "click", () => {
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

on("resetProgressBtn", "click", () => {
  if (confirm("◎○△×の記録とマイノートをすべて初期化しますか？")) {
    store = { status: {}, notes: {} };
    saveStore();
    renderHome();
  }
});

function renderStatsView(pool) {
  const rateEl = document.getElementById("statsMasteryRate");
  const chartBox = document.getElementById("radarChartBox");
  const detailEl = document.getElementById("statsDetailList");
  if (!rateEl || !chartBox || !detailEl) return;

  const totalCounts = calcCounts(pool);
  const overallMastered = totalCounts.perfect + totalCounts.correct;
  const overallPct = pool.length ? Math.round((overallMastered / pool.length) * 100) : 0;
  rateEl.textContent = `定着率 ${overallPct}%（${overallMastered}/${pool.length}問）`;

  const stats = CATEGORIES.map(cat => {
    const qs = pool.filter(q => q.category === cat.id);
    const c = calcCounts(qs);
    const total = qs.length;
    const mastered = c.perfect + c.correct;
    const attempted = total - c.unseen;
    return {
      id: cat.id,
      name: cat.name,
      shortName: SHORT_NAMES[cat.id] || cat.name,
      total,
      counts: c,
      masteryRate: total ? mastered / total : 0,
      attemptRate: total ? attempted / total : 0
    };
  });

  const cx = 170, cy = 148, maxR = 84;
  const angles = stats.map((_, i) => (-90 + i * 60) * Math.PI / 180);
  const pt = (r, idx) => [
    (cx + r * Math.cos(angles[idx])).toFixed(1),
    (cy + r * Math.sin(angles[idx])).toFixed(1)
  ];

  const gridPolygons = [0.2, 0.4, 0.6, 0.8, 1.0].map(level => {
    const pts = angles.map((_, i) => pt(maxR * level, i).join(",")).join(" ");
    const stroke = level === 1.0 ? "#94a3b8" : "#e2e8f0";
    return `<polygon points="${pts}" fill="none" stroke="${stroke}" stroke-width="1"/>`;
  }).join("");

  const axisLines = angles.map((_, i) => {
    const [x, y] = pt(maxR, i);
    return `<line x1="${cx}" y1="${cy}" x2="${x}" y2="${y}" stroke="#e2e8f0" stroke-width="1"/>`;
  }).join("");

  const attemptPts = stats.map((s, i) => pt(maxR * s.attemptRate, i).join(",")).join(" ");
  const masteryPts = stats.map((s, i) => pt(maxR * s.masteryRate, i).join(",")).join(" ");

  const dots = stats.map((s, i) => {
    const [x, y] = pt(maxR * s.masteryRate, i);
    return `<circle cx="${x}" cy="${y}" r="3.5" fill="#0077c2"/>`;
  }).join("");

  const labels = stats.map((s, i) => {
    const labelR = maxR + 16;
    const [x, y] = pt(labelR, i);
    const pct = Math.round(s.masteryRate * 100);
    let anchor = "middle";
    let dy = 0;
    if (i === 0) dy = -8;
    else if (i === 3) dy = 12;
    else if (i === 1 || i === 2) anchor = "start";
    else anchor = "end";

    return `
      <text x="${x}" y="${Number(y) + dy}" text-anchor="${anchor}" font-size="11" font-weight="700" fill="#1f2937">${s.shortName}</text>
      <text x="${x}" y="${Number(y) + dy + 13}" text-anchor="${anchor}" font-size="11" font-weight="700" fill="#0077c2">${pct}%</text>
    `;
  }).join("");

  chartBox.innerHTML = `
    <svg viewBox="0 0 340 296" role="img" aria-label="ジャンル別6角形レーダーチャート">
      ${gridPolygons}
      ${axisLines}
      <polygon points="${attemptPts}" fill="rgba(2, 132, 199, 0.14)" stroke="#38bdf8" stroke-width="1.5" stroke-dasharray="3 2"/>
      <polygon points="${masteryPts}" fill="rgba(0, 119, 194, 0.38)" stroke="#0077c2" stroke-width="2"/>
      ${dots}
      ${labels}
    </svg>
  `;

  detailEl.innerHTML = "";
  stats.forEach(s => {
    const pct = Math.round(s.masteryRate * 100);
    const card = document.createElement("div");
    card.className = "stat-detail-card";
    card.innerHTML = `
      <div class="stat-detail-top">
        <span>${s.name}</span>
        <span style="color:var(--primary);">${pct}%（${s.counts.perfect + s.counts.correct}/${s.total}問）</span>
      </div>
      <div class="stat-detail-nums">
        <span>◎ ${s.counts.perfect}</span>
        <span>○ ${s.counts.correct}</span>
        <span>△ ${s.counts.review}</span>
        <span>× ${s.counts.wrong}</span>
        <span>未 ${s.counts.unseen}</span>
      </div>
    `;
    detailEl.appendChild(card);
  });
}

on("tabPracticeBtn", "click", () => {
  document.getElementById("tabPracticeBtn")?.classList.add("active");
  document.getElementById("tabStatsBtn")?.classList.remove("active");
  document.getElementById("practiceTabContent")?.classList.remove("hidden");
  document.getElementById("statsTabContent")?.classList.add("hidden");
});

on("tabStatsBtn", "click", () => {
  document.getElementById("tabStatsBtn")?.classList.add("active");
  document.getElementById("tabPracticeBtn")?.classList.remove("active");
  document.getElementById("statsTabContent")?.classList.remove("hidden");
  document.getElementById("practiceTabContent")?.classList.add("hidden");
});

function searchQuestions(pool, rawQuery) {
  const keywords = rawQuery.trim().toLowerCase().split(/[\s\u3000]+/).filter(Boolean);
  if (!keywords.length) return [];
  return pool.filter(q => {
    const haystack = [
      q.id,
      q.wikiTitle || "",
      q.question || "",
      ...(q.choices || []),
      ...(q.explanations || []),
      store.notes[q.id] || ""
    ].join(" ").toLowerCase();
    return keywords.every(kw => haystack.includes(kw));
  });
}

function handleSearchInput() {
  const inputEl = document.getElementById("searchInput");
  const clearBtn = document.getElementById("clearSearchBtn");
  const normalArea = document.getElementById("normalPracticeArea");
  const resultsArea = document.getElementById("searchResultsArea");
  if (!inputEl || !normalArea || !resultsArea) return;

  const query = inputEl.value;
  if (!query.trim()) {
    clearBtn?.classList.add("hidden");
    normalArea.classList.remove("hidden");
    resultsArea.classList.add("hidden");
    currentSearchHits = [];
    return;
  }

  clearBtn?.classList.remove("hidden");
  normalArea.classList.add("hidden");
  resultsArea.classList.remove("hidden");

  const pool = getFilteredQuestions();
  currentSearchHits = searchQuestions(pool, query);

  const countText = document.getElementById("searchCountText");
  const startAllBtn = document.getElementById("startSearchQuizBtn");
  const listEl = document.getElementById("searchResultList");

  countText.textContent = `検索結果：${currentSearchHits.length}件`;
  startAllBtn?.classList.toggle("hidden", currentSearchHits.length === 0);
  listEl.innerHTML = "";

  if (currentSearchHits.length === 0) {
    listEl.innerHTML = `<div style="padding:18px 4px;text-align:center;color:var(--muted);font-size:13px;">一致する問題が見つかりませんでした。別のキーワードや「すべての級」でお試しください。</div>`;
    return;
  }

  const catMap = Object.fromEntries(CATEGORIES.map(c => [c.id, c.name]));
  const frag = document.createDocumentFragment();
  const displayLimit = 80;

  currentSearchHits.slice(0, displayLimit).forEach((q, idx) => {
    const st = STATUS_META[getStatus(q.id)] || STATUS_META.unseen;
    const item = document.createElement("div");
    item.className = "search-item";
    const visualTag = (q.imageUrl && !hiddenImageIds.has(q.id)) ? `<span class="badge badge-visual">図版</span>` : "";
    item.innerHTML = `
      <div class="search-item-top">
        <div class="badges">
          <span class="q-id">${q.id}</span>
          <span class="badge badge-grade">${q.grade || ""}</span>
          <span class="badge">${catMap[q.category] || ""}</span>
          ${visualTag}
        </div>
        <span class="status-pill" style="background:${st.color};">${st.label}</span>
      </div>
      <div class="search-item-q"></div>
      <div class="search-item-sub"></div>
    `;
    item.querySelector(".search-item-q").textContent = q.question;
    item.querySelector(".search-item-sub").textContent = q.wikiTitle ? `関連項目：${q.wikiTitle}` : "";
    item.addEventListener("click", () => {
      startQuiz(currentSearchHits, `検索「${query.trim()}」`, idx);
    });
    frag.appendChild(item);
  });

  if (currentSearchHits.length > displayLimit) {
    const moreNote = document.createElement("div");
    moreNote.style.cssText = "padding:10px 4px;text-align:center;color:var(--muted);font-size:12px;";
    moreNote.textContent = `上位${displayLimit}件を表示中（全${currentSearchHits.length}件を「ヒット問題を演習」で解けます）`;
    frag.appendChild(moreNote);
  }

  listEl.appendChild(frag);
}

on("searchInput", "input", handleSearchInput);
on("clearSearchBtn", "click", () => {
  const inputEl = document.getElementById("searchInput");
  if (!inputEl) return;
  inputEl.value = "";
  handleSearchInput();
  inputEl.focus();
});
on("startSearchQuizBtn", "click", () => {
  const query = document.getElementById("searchInput")?.value.trim() || "";
  startQuiz(currentSearchHits, `検索「${query}」`);
});

loadAllQuestions();
