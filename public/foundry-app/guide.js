// The "How it works" page: what to do next, the loop, the plan, how a click travels, and the words used here.
// Every number and every tick on it is read from the last sync. Nothing is ticked by hand.
const HOW = {
  loop: [
    { id: "learn", name: "Learn", line: "The Mac reads. You choose what.", color: "#98a5d0",
      happens: "A learner reads the library around the clock and writes short notes, each tied to its source. Every night a second pass checks notes against their sources and takes the unsupported ones out of use.",
      you: "Add a source, move a raw folder into the library, or have the local models write study questions on a topic you pick.",
      back: "Passages you can search, checked notes, and rows that later train and test the model." },
    { id: "act", name: "Act", line: "You ask. Local models do the work.", color: "#8fbfa6",
      happens: "Your ask becomes one of eight missions. The specialist plans and answers, the worker reads and writes, and the checker, from another model family, disputes. Plain code checks every quote.",
      you: "Type the ask, read the short form, and start it now or with the next sync.",
      back: "A cited answer, a tested script, new facts with quotes, or a brief you can run again." },
    { id: "feedback", name: "Give feedback", line: "Your judgment steers the next run.", color: "#d9a3c4",
      happens: "A mission stops where a person must decide. Finished work can be marked right or wrong. Every send-back and every wrong mark joins the list of failures.",
      you: "Approve, or send it back with a reason. Mark a finished result right or wrong, and say what was wrong.",
      back: "A new try that follows your note, and material for the next lesson." },
    { id: "eval", name: "Evaluate", line: "Scores decide what stays.", color: "#e8bb6a",
      happens: "Fixed questions with known answers go through the real path. New rules and new models sit a sealed exam that training never sees.",
      you: "Read the score against its limit. Below the limit, open the step it names.",
      back: "Proof that a change helped. A rule or a model that does not raise the score is thrown out." },
    { id: "watch", name: "Monitor", line: "Is it healthy, and is it still learning?", color: "#4f9fb2",
      happens: "The Mac records its own memory, backups, tests, nightly run and learner. This page reads those records.",
      you: "Look once in the morning. A line marked Look or Old says what to open.",
      back: "One list that shows trouble before it costs you a day." },
  ],
  missions: {
    answer: ["A question", "Nothing. It runs to the end.", "An answer with its sources"],
    script: ["What the script should do, with its inputs", "After the spec, before any code is written", "A script, its tests and the evidence"],
    solve: ["A solution from the shelf, and a focus if you have one", "When the facts are ready to accept", "New facts with quotes in that solution's ledger"],
    source: ["One registered source", "Before files are copied into the library", "Files that search can find"],
    design: ["One sentence about the problem", "When the brief is drafted", "A solution you can run again and again"],
    teach: ["A topic", "When the rows are ready to keep", "Training rows, and sealed exam questions"],
    tune: ["The number of iterations", "Before training starts", "An adapter with a verdict against the base model"],
    improve: ["Nothing. It reads its own failures.", "When a rule has passed its trial", "One rule that raised the score, or none"],
  },
  terms: [
    ["Sync", "One call that sends what waits and reads the state of the Mac. It runs once an hour while a page is open, or when you press Sync now."],
    ["Waiting list", "Actions you started that have not left the browser yet. They go out together with the next sync."],
    ["Follow", "Looks at running work every 15 seconds, for ten minutes at most."],
    ["Bridge", "The small program on the Mac that takes requests from this site. It runs only a fixed list of actions."],
    ["Mission", "A fixed row of steps that turns one ask into one result. It keeps running when you close the page."],
    ["Block and socket", "A block is one step. A socket is an open place where a spare block, such as an extra approval, can be plugged in."],
    ["Round", "One pass of a loop. More rounds find more and take longer."],
    ["Specialist, worker, checker", "The three local models. The specialist knows the subject, the worker reads and writes code, the checker disputes the result."],
    ["Passage", "A piece of a source document, a few paragraphs long, that search returns."],
    ["Learned note", "One sentence the learner took from a passage. A mission reads the passage behind it, not the note."],
    ["Ledger", "The facts you accepted for one solution, each with its quote. The next run starts from them."],
    ["Row", "A question with its answer and quote, written from your library. Rows train a model."],
    ["Appropriation", "A law that lets an agency make obligations and pay from the Treasury for a stated purpose."],
    ["Apportionment", "OMB divides the money by time, program or project. An agency may not obligate more than its part."],
    ["Allotment", "The head of an agency passes a part of the apportionment on to the people who may obligate it."],
    ["Commitment", "Money set aside inside the agency for something that will be ordered. It does not bind the government yet."],
    ["Obligation", "An order, a contract or another act that legally binds the government to pay, now or later."],
    ["Outlay", "The payment that settles an obligation."],
    ["Expired account", "The time for new obligations is over. For five years old ones can still be adjusted and paid."],
    ["Canceled account", "After those five years the account is closed. What is left can no longer be used."],
    ["Sealed exam", "Questions from one document in ten, kept out of training. Rules and adapters are judged on them."],
    ["Playbook", "Rules that raised the exam score. Each later mission works with them. Any rule can be switched off."],
    ["Adapter", "A small trained layer on top of the base model. It is kept only if it beats the base model."],
    ["Coach and ticket", "When three local rules fail, a ticket asks Claude Code for one. That rule sits the same exam."],
    ["Rehearsal", "Plays a mission's path in the building. Nothing starts on the Mac."],
    ["Raw store and library", "The raw store holds original files. Only files in the library are searchable. Promote copies from one to the other."],
  ],
};

// What the page knows about each measure. "limit" is the starting limit; raise it when the scores allow.
const pct = v => `${Math.round(v * 1000) / 10}%`, H = 3600, DAY = 86400;
const MEASURES = [
  { id: "learner", tag: "last notes", at: "learn", name: "Learner", max: 3 * H, read: s => [`${(s.value / 1e6).toFixed(2)} million notes`, true], good: "wrote notes in the last 3 hours", fix: ["Open Models", "/models"] },
  { id: "index", tag: "index", at: "learn", name: "Searchable passages", read: s => [`${(s.value / 1e6).toFixed(2)} million`, s.ok], good: "every passage can be searched by meaning", fix: ["Open Pipeline", "/pipeline"] },
  { id: "claims", tag: "unsupported notes", at: "learn", name: "Notes the source does not support", max: 2 * DAY, read: s => [`${pct(s.value)} of ${s.n.toLocaleString()} checked`, s.value <= 0.1], good: "10% or less. The bad ones are already out of use", fix: ["Search the notes", "/search"], less: 1 },
  { id: "quiz", tag: "quiz", at: "eval", name: "Quiz through the real agent", max: 9 * DAY, read: s => [`${s.right} of ${s.n}, ${pct(s.value)}`, s.value >= 0.9], good: "90% or more", fix: ["Run the quiz", "quiz"] },
  { id: "answers", tag: "wrong statements", at: "eval", name: "Delivered answers with a wrong statement", max: 9 * DAY, read: s => [`${pct(s.value)} of ${s.n}`, s.value <= 0.05], good: "5% or less", fix: ["Learn from failures", "improve"], less: 1 },
  { id: "search", tag: "search", at: "eval", name: "Search finds the right passage in ten", max: 2 * DAY, read: s => [`${pct(s.value)} of ${s.n} questions`, s.value >= 0.65], good: "65% or more", fix: ["Open Library", "library"] },
  { id: "nightly", tag: "nightly run", at: "watch", name: "Nightly run", max: 26 * H, read: s => [s.running ? "running now" : s.ok ? "finished clean" : "finished with an error", s.ok || s.running], good: "finished clean in the last 26 hours", fix: ["Read its log", "/monitor"] },
  { id: "memory", tag: "free memory", at: "watch", name: "Free memory", max: H, snap: 1, read: s => [`${Math.round(s.value)}%`, s.value >= s.floor + 10], good: "25% or more. The governor steps in at 15%", fix: ["Open Models", "/models"] },
  { id: "backup", tag: "backup", at: "watch", name: "Database backup", max: 26 * H, read: s => [s.ok ? `${(s.value / 1e9).toFixed(0)} GB written` : "failed", s.ok], good: "written in the last 26 hours", fix: ["Read the nightly log", "/monitor"] },
  { id: "tests", tag: "tests", at: "watch", name: "Regression tests", max: 9 * DAY, read: s => [`${s.value} of ${s.n} pass`, s.ok], good: "all pass", fix: ["Read the nightly log", "/monitor"] },
];
const ago = t => { const s = Math.max(0, Date.now() / 1000 - t); return s < 90 ? "just now" : s < 5400 ? `${Math.round(s / 60)} min ago` : s < 1.5 * DAY ? `${Math.round(s / H)} h ago` : `${Math.round(s / DAY)} days ago`; };
const WORDS = { good: ["Good", "wired"], look: ["Look", "none"], old: ["Old", "part"], none: ["No record", "built"] };

// x carries what the app holds: L, S, SOL, MISSIONS and a few helpers.
function measure(m, x) {
  const s = x.L.signs?.[m.id];
  if (!s) return { m, st: "none", now: "no record in the last sync", when: "" };
  const [now, ok] = m.read(s), old = m.max && (m.snap ? x.L.signs.now : Date.now() / 1000) - s.at > m.max;
  const d = s.prev == null || s.prev === s.value ? "" : `, ${(s.value > s.prev) === !m.less ? "better" : "worse"} than ${pct(s.prev)} before`;
  return { m, st: !ok ? "look" : old ? "old" : "good", now: now + d, when: ago(s.at) };
}
const facts = x => {
  const f = x.L.flows, c = x.L.lab?.tuning?.counts || { train: 0, valid: 0, exam: 0 }, done = m => f.some(y => y.mission === m && y.status === "done");
  return { f, c, done, wait: f.filter(y => y.status === "waiting"), loose: x.loose(), run: f.filter(y => y.status === "running"), rated: f.filter(y => y.rating), unrated: f.filter(y => y.status === "done" && !y.rating && ["answer", "script", "solve"].includes(y.mission)), topic: x.L.lab?.tuning?.suggest?.[0] || "expired and canceled appropriations" };
};

// The plan. "ok" comes from the record on the Mac, so a step is ticked only when it really happened.
function plan(x) {
  const k = facts(x), lab = x.L.lab, seen = lab?.solutions?.reduce((a, s) => a + (s.facts || 0), 0) || 0;
  return [
    { t: "Connect the Mac", why: "The site reads it once an hour and on Sync now.", ok: x.L.on, now: x.L.on ? "connected" : "not connected", b: ["Sync now", 'data-act="syncnow"'] },
    { t: "Ask one question", why: "The shortest full trip: search, answer, check. It took 40 seconds and 31 seconds in the two runs of December 21.", ok: k.done("answer"), now: k.done("answer") ? "done" : "not run yet", b: ["Ask a question", 'data-run2="answer"'] },
    { t: "Mark one result right or wrong", why: "Your verdict is the first thing the lab can learn from.", ok: k.rated.length > 0, now: `${k.rated.length} marked`, b: k.unrated[0] ? ["Open the newest result", `data-flow="${k.unrated[0].id}"`] : ["Ask a question first", 'data-run2="answer"'] },
    { t: "Get one tested script", why: "It proves the approval stop, the tests and the repair loop.", ok: k.done("script"), now: k.done("script") ? "done" : "not run yet", b: ["Describe a script", 'data-run2="script"'] },
    { t: "Fill the sealed exam", why: "Nothing can be judged without it. Write rows topic by topic. One document in ten goes to the exam.", ok: k.c.exam >= 16, now: `${k.c.exam} of 16 questions, ${k.c.train} training rows`, part: k.c.exam / 16, b: [`Write rows: ${k.topic}`, `data-topic="${x.esc(k.topic)}"`] },
    { t: "Run one solution", why: "Start with where an FMR rule comes from. Its regulations and statutes are in the library. CVN 79 and F-35 come later, from the raw J-book PDFs.", ok: seen > 0, now: `${seen} accepted facts`, b: ["Set up the run", 'data-run2="solve" data-sol="fmr-rule-authority"'] },
    { t: "Keep one lesson", why: "The Mac turns its failures into a rule, and the exam decides whether it stays.", ok: !!lab?.playbook?.rules?.length, now: `${lab?.playbook?.rules?.length || 0} rules in the playbook`, b: ["Learn from failures", 'data-run2="improve"'], need: k.c.exam < 16 ? "after the sealed exam" : "" },
    { t: "Switch on the evening run", why: "Each evening it writes one topic of rows or tests one lesson. It adopts nothing without you.", ok: !!lab?.autopilot?.on, now: lab?.autopilot?.on ? `on, at ${lab.autopilot.hour}:00` : "off", b: ["Open Improve", 'data-go="improve"'] },
    { t: "Train and test one adapter", why: "The first run proves the pipeline. The adapter stays only if it wins.", ok: !!lab?.tuning?.adapters?.length, now: `${k.c.train} of 200 training rows`, part: k.c.train / 200, b: ["Open Tuning", 'data-go="tuning"'], need: k.c.train < 200 || k.c.exam < 16 ? "after 200 rows and 16 sealed questions" : "" },
  ];
}

// One thing to do now, with the reason. First what is broken, then what waits for a person, then the plan.
function nextStep(x) {
  const k = facts(x), off = x.asleep(), p = plan(x);
  if (!x.L.on) return { t: "Connect the Mac", why: "This page has no reading from the Mac yet, so nothing can start. You can still rehearse every mission.", b: ["Sync now", 'data-act="syncnow"'] };
  if (off) return { t: "Start the models", why: `${off[0].toUpperCase() + off.slice(1)} is off. Missions stop at their first model step until it is on.`, b: ["Open Models", 'data-href="/models"'], bad: 1 };
  if (k.wait.length) return { t: k.wait.length > 1 ? `Decide on ${k.wait.length} missions` : "One mission waits for you", why: k.wait[0].title, b: ["Decide now", 'data-go="desk"'] };
  if (k.loose.length) return { t: "Read a spec that waits", why: k.loose[0].ask.slice(0, 160), b: ["Open Your desk", 'data-go="desk"'] };
  if (k.run.length) return { t: "A mission is running", why: `${k.run[0].title}. Press Follow at the top to watch it.`, b: ["Open it", `data-flow="${k.run[0].id}"`] };
  const i = p.findIndex(s => !s.ok && !s.need), s = p[i];
  if (!s) return { t: "The plan is complete", why: "Keep the rhythm: decide in the morning, ask during the day, read the scores each week.", b: ["Open Solutions", 'data-go="solutions"'] };
  return { t: s.t, why: s.why, b: s.b, step: i + 1 };
}

const button = (b, c = "") => `<button class="b ${c}" ${b[1]}>${x_(b[0])}</button>`, x_ = t => String(t).replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`);
const fixB = f => f[1] === "quiz" ? `<button class="b" data-act="quiz">${f[0]}</button>` : f[1] === "improve" ? `<button class="b" data-go="improve">${f[0]}</button>` : f[1][0] === "/" ? `<button class="b" data-href="${f[1]}">${f[0]}</button>` : `<button class="b" data-go="${f[1]}">${f[0]}</button>`;
const mark = st => `<span class="pill ${WORDS[st][1]}">${WORDS[st][0]}</span>`;

function station(id, x) {
  const o = HOW.loop.find(s => s.id === id), k = facts(x), lab = x.L.lab, ms = MEASURES.filter(m => m.at === id).map(m => measure(m, x)), n = lab?.signals?.length || 0;
  const own = {
    act: [["Models", x.asleep() ? "look" : x.L.models ? "good" : "none", x.asleep() ? `${x.asleep()} is off` : x.L.models ? "answering" : "no record", "", ""], ["Missions finished", k.f.some(y => y.status === "done") ? "good" : "none", `${k.f.filter(y => y.status === "done").length} of ${k.f.length} on record`, "", ""], ["Running now", "good", k.run.length ? k.run.map(y => x.esc(y.title)).join("<br>") : "nothing", "", ""]],
    feedback: [["Waiting for your decision", k.wait.length + k.loose.length ? "look" : "good", String(k.wait.length + k.loose.length), "", "none waits"], ["Finished work you have not marked", k.unrated.length ? "look" : "good", String(k.unrated.length), "", "none is left unmarked"], ["Marked", k.rated.length ? "good" : "none", `${k.rated.filter(y => y.rating.good).length} right, ${k.rated.filter(y => !y.rating.good).length} wrong`, "", ""], ["Failures the lab can learn from", n >= 3 ? "good" : "none", String(n), "", "3 or more, so a lesson has material"]],
    watch: [["Link to the Mac", x.L.on ? "good" : "look", x.L.on ? "answered the last sync" : "no answer", "", ""], ["Disk free", (x.L.health?.ai_data_free_gb ?? 0) >= 150 ? "good" : "look", `${x.L.health?.ai_data_free_gb ?? "?"} GB`, "", "150 GB or more"]],
  }[id] || [];
  const rows = [...own.map(([a, st, now, when, good]) => [a, mark(st), now, when, good, ""]), ...ms.map(r => [r.m.name, mark(r.st), r.now, r.when, r.m.good, r.st === "good" ? "" : fixB(r.m.fix)])];
  const go = { learn: [["Write training rows", `data-topic="${x.esc(k.topic)}"`], ["Add a source", 'data-run2="source"'], ["Search the library", 'data-href="/search"']], act: [["Ask a question", 'data-run2="answer"'], ["Get a script", 'data-run2="script"'], ["Run a solution", 'data-run2="solve" data-sol="fmr-rule-authority"']], feedback: [k.wait[0] ? ["Decide now", `data-flow="${k.wait[0].id}"`] : ["Open Missions", 'data-go="missions"'], ...(k.unrated[0] ? [["Mark the newest result", `data-flow="${k.unrated[0].id}"`]] : [])], eval: [["Run the quiz", 'data-act="quiz"'], ["Open the scoreboard", 'data-go="missions"'], ["Learn from failures", 'data-run2="improve"']], watch: [["Sync now", 'data-act="syncnow"'], ["Downloads and logs", 'data-href="/monitor"'], ["Models", 'data-href="/models"']] }[id];
  return `<div class="c3"><div><h3>What happens</h3><p>${o.happens}</p></div><div><h3>What you do</h3><p>${o.you}</p></div><div><h3>What comes back</h3><p>${o.back}</p></div></div><p class="row" style="margin:18px 0 6px">${go.map((b, i) => button(b, i ? "" : "blu")).join("")}</p>${rows.length ? x.table(["Measure", "State", "Now", "Recorded", "Good means", ""], rows) : ""}`;
}
const worst = (id, x) => { const r = MEASURES.filter(m => m.at === id).map(m => measure(m, x).st), k = facts(x); if (id === "act") r.push(x.asleep() ? "look" : x.L.models ? "good" : "none"); if (id === "feedback") r.push(k.wait.length + k.loose.length + k.unrated.length ? "look" : "good"); if (id === "watch") r.push(x.L.on ? "good" : "look"); return ["look", "old", "none", "good"].find(s => r.includes(s)) || "none"; };
const short = (id, x) => { const bad = ["look", "old"].map(z => MEASURES.filter(m => m.at === id).map(m => measure(m, x)).find(r => r.st === z)).find(Boolean); if (bad) return `${bad.m.tag}, ${bad.st === "old" ? bad.when : bad.now.split(" of ")[0]}`; const s = x.L.signs || {}, k = facts(x); return { learn: s.learner ? `${(s.learner.value / 1e6).toFixed(2)}M notes` : "no record", act: `${k.f.filter(y => y.status === "done").length} finished`, feedback: `${k.wait.length + k.loose.length + k.unrated.length} for you`, eval: s.quiz ? `quiz ${pct(s.quiz.value)}` : "no record", watch: x.L.on ? "Mac answers" : "no link" }[id]; };

function find(q, x) {
  const t = q.trim().toLowerCase(), hit = s => !t || s.toLowerCase().includes(t);
  const ms = x.MISSIONS.filter(m => hit(m.name + m.sub + HOW.missions[m.id].join(" "))), ts = HOW.terms.filter(([a, b]) => hit(a + " " + b));
  return (ms.length ? `<h3 class="gh">Eight missions</h3><div class="flow">${ms.map(m => { const [g, s, r] = HOW.missions[m.id]; return `<div class="sol"><b>${m.name}</b><dl class="gd"><dt>You give</dt><dd>${g}</dd><dt>It stops</dt><dd>${s}</dd><dt>You get</dt><dd>${r}</dd></dl><p>${m.steps.length} steps: ${m.steps.map(i => x.block(i).name).join(", ")}.</p><div class="row"><button class="b ${x.L.write ? "blu" : ""}" data-run2="${m.id}">${x.L.write ? "Set it up" : "Rehearse"}</button></div></div>`; }).join("")}</div>` : "")
    + (ts.length ? `<h3 class="gh">Words used here</h3><dl class="gw">${ts.map(([a, b]) => `<div><dt>${a}</dt><dd>${b}</dd></div>`).join("")}</dl>` : "")
    + (t && !ms.length && !ts.length ? "<p>Nothing here matches.</p>" : "")
    + (t ? `<p class="row"><button class="b blu" data-href="/search?q=${encodeURIComponent(q.trim())}">Search the library for this</button><button class="b" data-ask="${x_(q.trim())}">Ask the specialist</button></p>` : "");
}

function guideView(x) {
  const n = nextStep(x), p = plan(x), done = p.filter(s => s.ok).length, list = x.S.get().list, snap = x.S.get().snap, clock = t => new Date(t).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  const hop = (a, b, on) => `<li class="${on ? "on" : ""}"><b>${a}</b>${b}</li>`;
  return `<div class="lead"><span class="k">How it works</span><h2>Ask. Decide. <em>It gets better.</em></h2><p>You say what you need. The models on your Mac do the work, stop where you must decide, and learn from what went wrong. This page tells you where you are and what to do next.</p><p class="row"><button class="b blu" data-go="desk">Open Your desk: what only you can give</button><button class="b" data-go="steps">See each step as a cartoon, with its script and its button</button><button class="b" data-go="tracker">Track every action</button></p>
  <div class="nx ${n.bad ? "bad" : ""}"><div><span class="k">Do this next${n.step ? `, step ${n.step} of ${p.length}` : ""}</span><strong>${x.esc(n.t)}</strong><p>${x.esc(n.why)}</p></div>${button(n.b, "red")}</div></div>
  ${x.sec("The loop", "Five parts, always turning", `<div class="lp5" role="tablist" aria-label="The loop">${HOW.loop.map((s, i) => `<button role="tab" aria-selected="${x.stn === s.id}" data-stn="${s.id}" style="--c:${s.color}"><span class="k">${i + 1}</span><b>${s.name}</b><small>${s.line}</small><span class="lpn">${mark(worst(s.id, x))}${short(s.id, x)}</span></button>`).join("")}</div><div class="lpd" role="tabpanel">${station(x.stn, x)}</div><p>Limits are starting points. ${snap?.at ? `Read at ${clock(snap.at)}.` : ""}</p>`)}
  ${x.sec("The plan", `${done} of ${p.length} done`, `<div class="br" style="height:13px;margin:0 0 14px"><b style="width:${done / p.length * 100}%;background:var(--ok)"></b></div><ol class="pl">${p.map((s, i) => `<li class="${s.ok ? "ok" : n.step === i + 1 ? "now" : ""}"><span class="pn">${s.ok ? "✓" : i + 1}</span><div><b>${s.t}</b><p>${s.why}</p><code>${s.now}</code>${s.part != null && !s.ok ? `<div class="br"><b style="width:${Math.min(100, s.part * 100)}%"></b></div>` : ""}</div><div>${s.ok ? "" : s.need ? `<span class="k">${s.need}</span>` : button(s.b, n.step === i + 1 ? "blu" : "")}</div></li>`).join("")}</ol><p>A step is ticked when the Mac's own record shows it. You cannot tick one by hand.</p>`)}
  ${x.sec("A click", "How it reaches the Mac and comes back", `<ol class="hop">${hop("You press a button", "Nothing leaves the browser yet, unless the button says now.", !list.length)}${hop("Waiting list", list.length ? `${list.length} waiting to go.` : "Empty.", list.length)}${hop("Sync", snap?.at ? `Last ${clock(snap.at)}. Next ${x.nextAt()}, while a page is open.` : "None yet.")}${hop("The Mac works", "It keeps going when you close the page or lock the screen.", facts(x).run.length)}${hop("You see the result", "With the next sync, or as it happens with Follow.")}</ol>
  ${list.length ? x.table(["Waiting", ""], list.map(a => [x.esc(a.label), `<span class="row"><button class="b blu" data-sendq="${a.key}">Send now</button><button class="b" data-dropq="${a.key}">Remove</button></span>`])) : ""}
  <div class="c3" style="margin-top:20px"><div><h3>Goes at once</h3><p>Start now, Run now, Approve, Send back, Stop, Start the models, and settings.</p></div><div><h3>Waits for the sync</h3><p>Jobs from Sources, Raw store, Pipeline and Downloads, your right and wrong marks, and anything you start with the sync button.</p></div><div><h3>Why so few calls</h3><p>The site stays inside its free hosting limits. The Mac does the work, so the site only has to carry messages.</p></div></div><p class="row"><button class="b blu" data-act="syncnow">Sync now</button><button class="b" data-href="/runs">See the waiting list</button></p>`)}
  ${x.sec("Know more", "Look up a mission or a word", `<input class="f" id="gq" aria-label="Look up a mission or a word" placeholder="Try: ledger, script, sealed exam" value="${x_(x.q)}"><div id="gr">${find(x.q, x)}</div>`)}
  ${x.sec("Rhythm", "A normal week", x.table(null, PURPOSE.day.map(([a, b, c]) => [a, b, `<button class="b" data-go="${c}">${ROOMS.find(r => r.id === c).name}</button>`])))}
  ${x.sec("Who does what", "Local models are the backbone", x.table(["Job", "On the Mac", "Claude Code, the coach"], PURPOSE.who) + "<p>No mission needs Claude Code to run. If it is switched off, tickets wait and the rest keeps working.</p>")}
  ${x.sec("Safety", "What it cannot do", `<div class="why"><div><h3>No free commands</h3><p>The Mac accepts a fixed list of actions. Nothing you type reaches a shell.</p></div><div><h3>No silent approval</h3><p>A spec, a promotion and a set of facts each wait for you. Closing the page approves nothing.</p></div><div><h3>No false done</h3><p>A mission stops when the evidence does not support the result, and it says which step failed.</p></div></div>`)}
  ${x.sec("Set up", "Connect this site to a Mac", x.table(["Step", "What happens"], PURPOSE.work.slice(0, 2).map(([a, b], i) => [`${i + 1}. ${a}`, b])))}`;
}
