// Guess the Author: quiz logic. Data comes from data/quiz.js (window.QUIZ_DATA),
// which build/build_excerpts.py generates from Project Gutenberg texts.
(function () {
  "use strict";

  // Questions per round: the player picks one of these; the choice is remembered.
  const ROUND_SIZES = [5, 10, 15];
  const DEFAULT_ROUND_SIZE = 10;
  const ROUND_SIZE_KEY = "gta-round-size";
  // Number of answers per question: the player picks one; the choice is remembered.
  const CHOICE_COUNTS = [3, 4, 5];
  const DEFAULT_CHOICES = 3;
  const CHOICES_KEY = "gta-choices";
  // Degree of difficulty: how close the wrong answers are to the right one. Each
  // level sets which authors can be wrong answers (see distractorsFor()):
  //   sameForm   - only authors with a work in the excerpt's form (novel, poetry, play, essay);
  //   writtenGap - that work (any work, if not sameForm) was written within this many
  //                years of the excerpt's work;
  //   birthGap   - the author was born within this many years of the right author;
  //   pool       - wrong answers come from a run of this many such authors next to the
  //                right author in date order: a small pool keeps them close in time;
  //   minPool    - if fewer authors than this meet the limits, the nearest others in the
  //                same form (by date of work, then birth) are added to make up the number,
  //                but only those within topUpWrittenGap and topUpBirthGap (Medium's limits),
  //                so the pool can still fall short of minPool.
  const DIFFICULTIES = [
    { value: "easy", label: "Easy", sameForm: false, writtenGap: 75, birthGap: 100, pool: 60 },
    { value: "medium", label: "Medium", sameForm: true, writtenGap: 25, birthGap: 40, pool: 10 },
    { value: "hard", label: "Hard", sameForm: true, writtenGap: 12, birthGap: 30, pool: 6, minPool: 6, topUpWrittenGap: 25, topUpBirthGap: 40 },
  ];
  const DEFAULT_DIFFICULTY = "easy";
  const DIFFICULTY_KEY = "gta-difficulty";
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
  // "a12" -> Map {"any" => [1850, 1861, 1868], "novel" => [1850, 1861], "essay" => [1868]}.
  const authorForms = new Map();
  for (const w of data.works) {
    if (!authorForms.has(w.author_id)) authorForms.set(w.author_id, new Map([["any", []]]));
    const forms = authorForms.get(w.author_id);
    if (!forms.has(w.form)) forms.set(w.form, []);
    forms.get(w.form).push(w.written);
    forms.get("any").push(w.written);
  }

  // The year of `authorId`'s work in `form` ("any" for any form) written nearest to
  // `year`, or null if the author has no work in that form.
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
    next: $("next-btn"), finalScore: $("final-score"), roundPlayed: $("round-played"), review: $("review"),
  };

  let roundLength = loadRoundSize();
  let difficulty = loadDifficulty();
  let choiceSetting = loadChoices();
  let choiceCount = choiceSetting;  // fixed for a round when it starts
  let roundLevel = difficulty;      // likewise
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

  // The settings menus are on the start screen only. "Play another round" keeps the
  // previous round's settings; "Start Over" goes back to the start screen to change them.
  const sizeSelects = [$("round-size")];
  function setRoundSize(n) {
    roundLength = n;
    for (const sel of sizeSelects) sel.value = String(n);
    try { localStorage.setItem(ROUND_SIZE_KEY, String(n)); } catch { /* storage unavailable */ }
  }
  for (const sel of sizeSelects) {
    sel.replaceChildren(...ROUND_SIZES.map((n) => new Option(String(n), String(n))));
    sel.addEventListener("change", () => setRoundSize(Number(sel.value)));
  }

  function loadChoices() {
    let n = NaN;
    try {
      n = Number(localStorage.getItem(CHOICES_KEY));
      // Before this setting existed, the difficulty level set the number of answers
      // (Easy 3, Medium 4, Hard 5): keep a returning player's number of answers.
      if (!n) n = { easy: 3, medium: 4, hard: 5 }[localStorage.getItem(DIFFICULTY_KEY)];
    } catch { /* storage unavailable */ }
    return CHOICE_COUNTS.includes(n) ? n : DEFAULT_CHOICES;
  }

  const choiceSelects = [$("answer-count")];
  function setChoices(n) {
    choiceSetting = n;
    for (const sel of choiceSelects) sel.value = String(n);
    try { localStorage.setItem(CHOICES_KEY, String(n)); } catch { /* storage unavailable */ }
  }
  for (const sel of choiceSelects) {
    sel.replaceChildren(...CHOICE_COUNTS.map((n) => new Option(String(n), String(n))));
    sel.addEventListener("change", () => setChoices(Number(sel.value)));
  }

  function loadDifficulty() {
    let v = DEFAULT_DIFFICULTY;
    try { v = localStorage.getItem(DIFFICULTY_KEY) || v; } catch { /* storage unavailable */ }
    return DIFFICULTIES.some((d) => d.value === v) ? v : DEFAULT_DIFFICULTY;
  }

  const difficultySelects = [$("difficulty")];
  function setDifficulty(v) {
    difficulty = v;
    for (const sel of difficultySelects) sel.value = v;
    try { localStorage.setItem(DIFFICULTY_KEY, v); } catch { /* storage unavailable */ }
  }
  for (const sel of difficultySelects) {
    sel.replaceChildren(...DIFFICULTIES.map((d) => new Option(d.label, d.value)));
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

  // The authors who can be wrong answers for an excerpt from `work` by `author` at
  // difficulty `level`, each with the year of the work that qualifies them, plus the
  // right author with the excerpt's year. "Written" is the publication year except
  // for works published long after they were written (Pepys's diary, written in the
  // 1660s, published 1825). If fewer than level.minPool authors meet the limits, the
  // nearest others within the level's top-up limits are added: by date of work, then by
  // birth, ties in random order.
  function candidatesFor(author, work, level) {
    const list = [{ author, year: work.written }];
    const others = [];
    for (const a of data.authors) {
      if (a.id === author.id) continue;
      const year = nearestWritten(a.id, level.sameForm ? work.form : "any", work.written);
      if (year === null) continue;
      const gap = Math.abs(year - work.written);
      const born = Math.abs(a.birth_year - author.birth_year);
      if (gap <= level.writtenGap && born <= level.birthGap) list.push({ author: a, year });
      else if (gap <= (level.topUpWrittenGap ?? Infinity) && born <= (level.topUpBirthGap ?? Infinity)) {
        others.push({ author: a, year, gap, born });
      }
    }
    const short = (level.minPool || 0) - (list.length - 1);
    if (short > 0) {
      const nearest = shuffle(others).sort((x, y) => x.gap - y.gap || x.born - y.born);
      for (const c of nearest.slice(0, short)) list.push({ author: c.author, year: c.year });
    }
    return list;
  }

  // Wrong answers for an excerpt from `work` by `author`.
  // 1. Candidates follow the round's difficulty level (see DIFFICULTIES). If that
  //    level has too few, the next easier level is used, and so on.
  // 2. In date order (ties in random order: shuffle, then a stable sort), take a
  //    run of level.pool + 1 candidates that contains the right author at a random
  //    place in the run (as far as the ends of the list allow), and draw the wrong
  //    answers at random from the rest of the run. A run centred on the right
  //    author would make the right answer usually the middle one by date; a random
  //    place removes that clue.
  // 3. If even Easy has too few, the nearest-born authors of any form are used.
  function distractorsFor(author, work) {
    const need = choiceCount - 1;
    const levels = DIFFICULTIES.slice(0, DIFFICULTIES.findIndex((d) => d.value === roundLevel) + 1).reverse();
    for (const level of levels) {
      const candidates = candidatesFor(author, work, level);
      if (candidates.length - 1 < need) continue;
      const line = shuffle(candidates).sort((a, b) => a.year - b.year);
      const at = line.findIndex((c) => c.author.id === author.id);
      const size = Math.min(level.pool + 1, line.length);
      // Possible starts of the run: it must contain `at` and fit inside the list.
      const lo = Math.max(0, at - size + 1);
      const hi = Math.min(at, line.length - size);
      const start = lo + Math.floor(Math.random() * (hi - lo + 1));
      const pool = line.slice(start, start + size).filter((c) => c.author.id !== author.id).map((c) => c.author);
      return shuffle(pool).slice(0, need);
    }
    return shuffle(data.authors.filter((a) => a.id !== author.id))
      .sort((a, b) => Math.abs(a.birth_year - author.birth_year) - Math.abs(b.birth_year - author.birth_year))
      .slice(0, need);
  }

  function lifeDates(a) {
    return `(${a.born}–${a.died})`;
  }

  function show(section) {
    for (const s of [els.start, els.question, els.summary]) s.hidden = s !== section;
  }

  function startRound() {
    round = buildRound();
    choiceCount = choiceSetting;
    roundLevel = difficulty;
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
    // The settings this round was played with; "Play another round" uses them again.
    const level = DIFFICULTIES.find((d) => d.value === roundLevel).label;
    els.roundPlayed.textContent = `This round: ${round.length} questions, ${choiceCount} choices, ${level}`;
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

  // Abandon the round and go back to the start screen, where the settings can be changed
  // (the menus keep the last ones chosen).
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
  setChoices(choiceSetting);
  setDifficulty(difficulty);
  $("start-btn").addEventListener("click", requestRound);
  els.next.addEventListener("click", next);
  $("start-over-btn").addEventListener("click", startOver);
  $("summary-start-over-btn").addEventListener("click", startOver);
  $("again-btn").addEventListener("click", requestRound);
  if (autostart) startRound();
})();
