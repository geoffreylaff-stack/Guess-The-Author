// Guess the Author: quiz logic. Data comes from data/quiz.js (window.QUIZ_DATA),
// which build/build_excerpts.py generates from Project Gutenberg texts.
(function () {
  "use strict";

  // Questions per round: the player picks one of these; the choice is remembered.
  const ROUND_SIZES = [5, 10, 15, 20, 25];
  const DEFAULT_ROUND_SIZE = 10;
  const ROUND_SIZE_KEY = "gta-round-size";
  // Degree of difficulty: the number of answer choices shown with each question.
  // The player picks one; the choice is remembered.
  const DIFFICULTIES = [
    { value: "easy", label: "Easy", choices: 3 },
    { value: "medium", label: "Medium", choices: 4 },
    { value: "hard", label: "Hard", choices: 5 },
  ];
  const DEFAULT_DIFFICULTY = "easy";
  const DIFFICULTY_KEY = "gta-difficulty";
  // Distractors: authors who wrote in the same form as the excerpt (novel, poetry,
  // play, essay) at about the same time (a work of that form written within
  // MAX_WRITTEN_GAP years of the excerpt's work) and were born within
  // MAX_BIRTH_GAP years of the correct author, drawn at random from a run of
  // POOL_SIZE such authors next to the correct one in date order. See distractorsFor().
  const POOL_SIZE = 10;
  const MAX_WRITTEN_GAP = 25;
  const MAX_BIRTH_GAP = 40;
  const SEEN_KEY = "gta-seen-excerpts";

  // Verdicts are picked at random, never the same one twice in a row. Each
  // "wrong" verdict ends by introducing the answer, which is shown beneath it,
  // in the present tense ("is", not "was").
  const VERDICTS = {
    right: [
      "Correct!",
      "Well read!",
      "Spot on!",
      "Exactly right!",
      "Right you are!",
      "Nicely done!",
      "Bravo!",
      "That's the one!",
      "A keen eye!",
      "You know your authors!",
    ],
    wrong: [
      "Not quite. The answer is:",
      "Mistaken identity. The real author is:",
      "Close, but no. The author is:",
      "Alas, no. The answer is:",
      "A fair guess, but this is by:",
      "Not quite right. This one belongs to:",
      "Another hand entirely. The writer is:",
      "Good try, but the answer is:",
      "Wrong shelf. The author is:",
    ],
  };
  const lastVerdict = { right: -1, wrong: -1 };

  function pickVerdict(kind) {
    const list = VERDICTS[kind];
    let i = Math.floor(Math.random() * (list.length - 1));
    if (i >= lastVerdict[kind]) i++;  // skip the one shown last time
    if (lastVerdict[kind] < 0) i = Math.floor(Math.random() * list.length);
    lastVerdict[kind] = i;
    return list[i];
  }

  const data = window.QUIZ_DATA;
  const authors = new Map(data.authors.map((a) => [a.id, a]));
  const works = new Map(data.works.map((w) => [w.id, w]));
  // When each author wrote in each form, from their works' `written` years:
  // "a12" -> Map {"novel" => [1850, 1861], "essay" => [1868]}.
  const authorForms = new Map();
  for (const w of data.works) {
    if (!authorForms.has(w.author_id)) authorForms.set(w.author_id, new Map());
    const forms = authorForms.get(w.author_id);
    if (!forms.has(w.form)) forms.set(w.form, []);
    forms.get(w.form).push(w.written);
  }

  // The year of `authorId`'s work in `form` written nearest to `year`, or null if
  // the author has no work in that form.
  function nearestWritten(authorId, form, year) {
    const years = authorForms.get(authorId)?.get(form);
    if (!years) return null;
    return years.reduce((best, y) => (Math.abs(y - year) < Math.abs(best - year) ? y : best));
  }

  const $ = (id) => document.getElementById(id);
  const els = {
    start: $("start"), question: $("question"), summary: $("summary"),
    count: $("q-count"), score: $("q-score"), excerpt: $("excerpt"), choices: $("choices"),
    reveal: $("reveal"), verdict: $("verdict"), ansAuthor: $("ans-author"), ansDates: $("ans-dates"),
    ansPoem: $("ans-poem"), ansTitle: $("ans-title"), ansYear: $("ans-year"), ansNote: $("ans-note"), ansLink: $("ans-link"),
    next: $("next-btn"), finalScore: $("final-score"), review: $("review"),
  };

  let roundLength = loadRoundSize();
  let difficulty = loadDifficulty();
  let choiceCount = choicesFor(difficulty);  // fixed for a round when it starts
  let round = [];
  let index = 0;
  let score = 0;
  let answered = false;
  let results = [];

  function shuffle(list) {
    const a = list.slice();
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  }

  function loadSeen() {
    try { return new Set(JSON.parse(localStorage.getItem(SEEN_KEY) || "[]")); }
    catch { return new Set(); }
  }
  function saveSeen(seen) {
    try { localStorage.setItem(SEEN_KEY, JSON.stringify([...seen])); } catch { /* storage unavailable */ }
  }

  function loadRoundSize() {
    let n = DEFAULT_ROUND_SIZE;
    try { n = Number(localStorage.getItem(ROUND_SIZE_KEY)) || n; } catch { /* storage unavailable */ }
    return ROUND_SIZES.includes(n) ? n : DEFAULT_ROUND_SIZE;
  }

  // Both selectors (start screen and end-of-round screen) show the same setting.
  const sizeSelects = [$("round-size"), $("round-size-again")];
  function setRoundSize(n) {
    roundLength = n;
    for (const sel of sizeSelects) sel.value = String(n);
    try { localStorage.setItem(ROUND_SIZE_KEY, String(n)); } catch { /* storage unavailable */ }
  }
  for (const sel of sizeSelects) {
    sel.replaceChildren(...ROUND_SIZES.map((n) => new Option(String(n), String(n))));
    sel.addEventListener("change", () => setRoundSize(Number(sel.value)));
  }

  function choicesFor(value) {
    return DIFFICULTIES.find((d) => d.value === value).choices;
  }
  function loadDifficulty() {
    let v = DEFAULT_DIFFICULTY;
    try { v = localStorage.getItem(DIFFICULTY_KEY) || v; } catch { /* storage unavailable */ }
    return DIFFICULTIES.some((d) => d.value === v) ? v : DEFAULT_DIFFICULTY;
  }

  // Both selectors (start screen and end-of-round screen) show the same setting.
  const difficultySelects = [$("difficulty"), $("difficulty-again")];
  function setDifficulty(v) {
    difficulty = v;
    for (const sel of difficultySelects) sel.value = v;
    try { localStorage.setItem(DIFFICULTY_KEY, v); } catch { /* storage unavailable */ }
  }
  for (const sel of difficultySelects) {
    sel.replaceChildren(...DIFFICULTIES.map((d) => new Option(`${d.label} (${d.choices} choices)`, d.value)));
    sel.addEventListener("change", () => setDifficulty(sel.value));
  }

  // Pick roundLength excerpts, each from a different author, preferring ones not shown before.
  // When the unseen passages cover too few authors for a full round, start afresh.
  function buildRound() {
    let seen = loadSeen();
    let pool = data.excerpts.filter((e) => !seen.has(e.id));
    const poolAuthors = new Set(pool.map((e) => works.get(e.work_id).author_id));
    if (poolAuthors.size < roundLength || pool.length < roundLength * 3) { seen = new Set(); pool = data.excerpts; }
    const usedAuthors = new Set();
    const picked = [];
    for (const e of shuffle(pool)) {
      const authorId = works.get(e.work_id).author_id;
      if (usedAuthors.has(authorId)) continue;
      usedAuthors.add(authorId);
      picked.push(e);
      if (picked.length === roundLength) break;
    }
    picked.forEach((e) => seen.add(e.id));
    saveSeen(seen);
    return picked;
  }

  // Wrong answers for an excerpt from `work` by `author`.
  // 1. Candidates are authors with a work in the excerpt's form written within
  //    MAX_WRITTEN_GAP years of the excerpt's work, who were born within
  //    MAX_BIRTH_GAP years of the correct author. Each is dated by that nearest
  //    work. "Written" is the publication year except for works published long
  //    after they were written (Pepys's diary, written 1660s, published 1825).
  // 2. In date order (ties in random order: shuffle, then a stable sort), take a
  //    run of POOL_SIZE + 1 candidates that contains the correct author at a
  //    random place in the run (as far as the ends of the list allow), and draw
  //    the distractors at random from the rest of the run. A run centred on the
  //    correct author would make the right answer usually the middle one by date;
  //    a random place removes that clue.
  // 3. If there are too few candidates (no other essayist wrote within 25 years
  //    of Pepys), the nearest-born authors of any form fill the remaining places.
  function distractorsFor(author, work) {
    const need = choiceCount - 1;
    const candidates = [{ author, year: work.written }];
    for (const a of data.authors) {
      if (a.id === author.id || Math.abs(a.birth_year - author.birth_year) > MAX_BIRTH_GAP) continue;
      const year = nearestWritten(a.id, work.form, work.written);
      if (year !== null && Math.abs(year - work.written) <= MAX_WRITTEN_GAP) candidates.push({ author: a, year });
    }
    const line = shuffle(candidates).sort((a, b) => a.year - b.year);
    const at = line.findIndex((c) => c.author.id === author.id);
    const size = Math.min(POOL_SIZE + 1, line.length);
    // Possible starts of the run: it must contain `at` and fit inside the list.
    const lo = Math.max(0, at - size + 1);
    const hi = Math.min(at, line.length - size);
    const start = lo + Math.floor(Math.random() * (hi - lo + 1));
    const pool = line.slice(start, start + size).filter((c) => c.author.id !== author.id).map((c) => c.author);
    const picked = shuffle(pool).slice(0, need);
    if (picked.length < need) {
      const chosen = new Set([author.id, ...picked.map((a) => a.id)]);
      const rest = shuffle(data.authors.filter((a) => !chosen.has(a.id)))
        .sort((a, b) => Math.abs(a.birth_year - author.birth_year) - Math.abs(b.birth_year - author.birth_year));
      picked.push(...rest.slice(0, need - picked.length));
    }
    return picked;
  }

  function lifeDates(a) {
    return `(${a.born}–${a.died})`;
  }

  function show(section) {
    for (const s of [els.start, els.question, els.summary]) s.hidden = s !== section;
  }

  function startRound() {
    round = buildRound();
    choiceCount = choicesFor(difficulty);
    index = 0;
    score = 0;
    results = [];
    show(els.question);
    renderQuestion();
  }

  function renderQuestion() {
    answered = false;
    const excerpt = round[index];
    const work = works.get(excerpt.work_id);
    const author = authors.get(work.author_id);
    const options = shuffle([author, ...distractorsFor(author, work)]);

    els.count.textContent = `Question ${index + 1} of ${round.length}`;
    els.score.textContent = `Score: ${score}`;
    els.excerpt.textContent = excerpt.text;
    els.choices.replaceChildren(...options.map((a) => {
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.dataset.authorId = a.id;
      btn.textContent = a.name;
      btn.addEventListener("click", () => answer(a.id));
      li.append(btn);
      return li;
    }));
    els.reveal.hidden = true;
    els.choices.scrollIntoView({ block: "nearest" });
  }

  // A poem's own title before the book it comes from: "“Ode to a Nightingale,” in ".
  function poemPrefix(excerpt) {
    if (!excerpt.poem) return "";
    const poem = excerpt.poem.replace(/^["“]|["”]$/g, "");
    return `“${poem}${/[?!]$/.test(poem) ? "" : ","}” in `;
  }

  function answer(authorId) {
    if (answered) return;
    answered = true;
    const excerpt = round[index];
    const work = works.get(excerpt.work_id);
    const author = authors.get(work.author_id);
    const right = authorId === author.id;
    if (right) score++;
    results.push({ right, author, work, excerpt, chosen: authors.get(authorId) });

    for (const btn of els.choices.querySelectorAll("button")) {
      btn.disabled = true;
      if (btn.dataset.authorId === author.id) btn.classList.add("correct");
      else if (btn.dataset.authorId === authorId) btn.classList.add("incorrect");
    }

    els.verdict.textContent = pickVerdict(right ? "right" : "wrong");
    els.verdict.className = "verdict " + (right ? "right" : "wrong");
    els.ansAuthor.textContent = author.name;
    els.ansDates.textContent = lifeDates(author);
    els.ansPoem.textContent = poemPrefix(excerpt);
    els.ansTitle.textContent = work.title;
    els.ansYear.textContent = work.published;
    els.ansNote.textContent = work.note ? ` (${work.note})` : "";
    // Works not on Project Gutenberg have no link: the answer card just leaves it out.
    const pgId = work.gutenberg_ids[0];
    els.ansLink.parentElement.hidden = !pgId;
    if (pgId) els.ansLink.href = `https://www.gutenberg.org/ebooks/${pgId}`;
    else els.ansLink.removeAttribute("href");
    els.score.textContent = `Score: ${score}`;
    els.next.textContent = index + 1 < round.length ? "Next question" : "See results";
    els.reveal.hidden = false;
    els.next.scrollIntoView({ block: "nearest" });
  }

  function next() {
    index++;
    if (index < round.length) renderQuestion();
    else renderSummary();
  }

  function renderSummary() {
    show(els.summary);
    els.finalScore.textContent = `You scored ${score} out of ${round.length}.`;
    els.review.replaceChildren(...results.map((r) => {
      const li = document.createElement("li");
      const mark = document.createElement("span");
      mark.className = r.right ? "mark-right" : "mark-wrong";
      mark.textContent = r.right ? "✓ " : "✗ ";
      const cite = document.createElement("cite");
      cite.textContent = r.work.title;
      li.append(mark, `${r.author.name}, ${poemPrefix(r.excerpt)}`, cite, ` (${r.work.published})`);
      if (!r.right) li.append(` — you chose ${r.chosen.name}`);
      return li;
    }));
    $("again-btn").scrollIntoView({ block: "nearest" });
  }

  // Abandon the round and go back to the start screen (the round-size and difficulty choices are kept).
  function startOver() {
    round = [];
    index = 0;
    score = 0;
    results = [];
    answered = false;
    show(els.start);
    window.scrollTo(0, 0);
  }

  // --- Updates ----------------------------------------------------------------
  // A tab left open keeps running the version it loaded. Before each new round, compare
  // this page's version (stamped into index.html by build/stamp_version.py) with the live
  // version.json. If the site has changed, load the new page and start the round there.
  // If the server still sends the old page (its caches can lag behind for a few minutes),
  // try again at a later round start: up to UPDATE_ATTEMPTS loads in all, waiting at
  // least 1, 2, 4 and then 8 minutes between them, which spans GitHub Pages' 10-minute
  // cache lifetime. Reloads happen only when the player starts a round, never mid-round.
  const versionMeta = document.querySelector('meta[name="site-version"]');
  const PAGE_VERSION = versionMeta ? versionMeta.content : "";
  const UPDATE_KEY = "gta-update";  // {version, attempts, last}: update loads tried in this tab
  const AUTOSTART_KEY = "gta-autostart";
  const VERSION_TIMEOUT_MS = 3000;
  const UPDATE_ATTEMPTS = 5;
  const RETRY_BASE_MS = 60 * 1000;

  function sessionGet(key) {
    try { return sessionStorage.getItem(key); } catch { return null; }
  }
  function sessionSet(key, value) {
    try { sessionStorage.setItem(key, value); return true; } catch { return false; }
  }
  function sessionRemove(key) {
    try { sessionStorage.removeItem(key); } catch { /* storage unavailable */ }
  }

  function readUpdate() {
    try {
      const u = JSON.parse(sessionGet(UPDATE_KEY) || "null");
      return u && typeof u.version === "string" && Number.isFinite(u.attempts) && Number.isFinite(u.last) ? u : null;
    } catch { return null; }
  }

  // Whether to load the page again for version `live`, and if so record the attempt.
  // Without storage the attempt cannot be recorded, so the tab plays on (no reload loop).
  function claimUpdateAttempt(live) {
    const u = readUpdate();
    const same = u && u.version === live;
    const attempts = same ? u.attempts : 0;
    if (attempts >= UPDATE_ATTEMPTS) return false;
    const wait = attempts === 0 ? 0 : RETRY_BASE_MS * 2 ** (attempts - 1);
    const elapsed = same ? Date.now() - u.last : Infinity;
    if (elapsed >= 0 && elapsed < wait) return false;  // too soon (a clock set back counts as long enough)
    return sessionSet(UPDATE_KEY, JSON.stringify({ version: live, attempts: attempts + 1, last: Date.now() }))
      && sessionSet(AUTOSTART_KEY, "1");
  }

  // The live version, or null if it cannot be had quickly (offline, opened from disk, slow).
  function liveVersion() {
    if (!PAGE_VERSION || location.protocol === "file:" || !window.fetch) return Promise.resolve(null);
    const ctrl = window.AbortController ? new AbortController() : null;
    const timer = setTimeout(() => { if (ctrl) ctrl.abort(); }, VERSION_TIMEOUT_MS);
    const check = fetch(`version.json?t=${Date.now()}`, { cache: "no-store", signal: ctrl ? ctrl.signal : undefined })
      .then((r) => (r.ok ? r.json() : null))
      .then((j) => (j && typeof j.version === "string" ? j.version : null))
      .catch(() => null);
    // Without AbortController, stop waiting after the timeout all the same.
    const giveUp = new Promise((resolve) => setTimeout(() => resolve(null), VERSION_TIMEOUT_MS + 100));
    return Promise.race([check, giveUp]).then((v) => { clearTimeout(timer); return v; });
  }

  let checking = false;
  function requestRound() {
    if (checking) return;
    checking = true;
    liveVersion().then((live) => {
      checking = false;
      if (live && live !== PAGE_VERSION && claimUpdateAttempt(live)) {
        // A new address each time makes the browser and the server's caches fetch the page
        // afresh, rather than hand back a saved copy (including one saved by a failed try).
        location.replace(`${location.pathname}?v=${encodeURIComponent(live)}&t=${Date.now()}`);
        return;
      }
      startRound();
    });
  }

  // After an update reload: tidy the address and start the round the player asked for.
  // If this page is the version that was sought, the update is done.
  const pending = readUpdate();
  if (pending && pending.version === PAGE_VERSION) sessionRemove(UPDATE_KEY);
  if (/[?&]v=/.test(location.search) && window.history && history.replaceState) {
    history.replaceState(null, "", location.pathname + location.hash);
  }
  const autostart = sessionGet(AUTOSTART_KEY) === "1";
  sessionRemove(AUTOSTART_KEY);

  setRoundSize(roundLength);
  setDifficulty(difficulty);
  $("start-btn").addEventListener("click", requestRound);
  els.next.addEventListener("click", next);
  $("start-over-btn").addEventListener("click", startOver);
  $("summary-start-over-btn").addEventListener("click", startOver);
  $("again-btn").addEventListener("click", requestRound);
  if (autostart) startRound();
})();
