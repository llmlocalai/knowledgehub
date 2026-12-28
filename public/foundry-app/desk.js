// "Your desk": the one place for what only a person can give. The goal, an ask, a judgment, two hands at the Mac.
// Everything on it comes from the last sync (part "desk", bridge/kh_owner.py). It uses the helpers of truth.js and is wired in the same way as build.js.
const Y = { tab: "", id: "", picks: {}, off: {}, later: {}, fid: "", ask: { kind: "answer", text: "", right: [""], example: "", where: "", never: "", sol: "" }, slot: "", png: {}, typed: "", twice: "", edit: "", msg: "", busy: false, g: "", done: {} };
try { const s = JSON.parse(localStorage.getItem("kh.desk") || "{}"); for (const k of ["tab", "id", "picks", "off", "later", "ask"]) if (s[k] != null) Y[k] = k === "ask" ? { ...Y.ask, ...s.ask } : s[k]; } catch {}
const keepY = () => { try { localStorage.setItem("kh.desk", JSON.stringify({ tab: Y.tab, id: Y.id, picks: Y.picks, off: Y.off, later: Y.later, ask: Y.ask })); } catch {} };
const ME = `<svg class="who" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="4.6" r="3.1"/><path d="M1.8 15c.4-4 2.8-6 6.2-6s5.8 2 6.2 6z"/></svg>`, IT = `<svg class="who" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 3h10v10H3zM5.5 0v3M10.5 0v3M5.5 13v3M10.5 13v3M0 5.5h3M0 10.5h3M13 5.5h3M13 10.5h3" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M6 6h4v4H6z"/></svg>`;
const DAY1 = 86400000, short2 = r => String(r || "").split("::")[0].split("/").pop().replace(/_\d{4}-\d\d-\d\d(?=\.)/, "").replace(/_/g, " "), pgOf = r => (String(r).split("::")[1] ? `passage ${String(r).split("::")[1]}` : "");
const DT = [["ask", "Ask", "Say what you need"], ["now", "Needs you", "One card at a time"], ["goal", "Goal", "You set one"], ["proof", "Proof", "What no model wrote"], ["limits", "Limits", "What it may never do"], ["watch", "Watch", "Trouble it handled"], ["knows", "Knows", "Its picture of the field"], ["risks", "Risks", "What could go wrong"]];

// ---------- everything that waits, in the order in which it holds up work
function deskItems(x) {
  const D = x.L.desk, out = [], add = o => out.push(o); if (!x.L.on) return out;
  if (!D) { add({ id: "old", kind: "hand", grp: "hand", t: "Install the newer bridge", h: { what: "Install the newer bridge", why: "This page needs it. The program that links this site to the Mac is older than the site.", file: "Install-Bridge.command", done: "This page fills with what waits for you." } }); return out; }
  for (const w of D.stopped || []) add({ id: w.id, kind: "stopped", grp: "stop", t: w.title, at: w.at, w });
  for (const w of D.waiting) add({ id: w.id, kind: "gate", grp: "stop", t: w.title, at: w.at, w });
  for (const r of D.runs) add({ id: r.run, kind: "run", grp: "stop", t: r.spec?.title || r.ask, w: { ...r, id: r.run, mission: "script", title: r.ask, gate: { title: "", body: r.body } } });
  for (const c of D.engine.waiting) add({ id: c.id, kind: "change", grp: "stop", t: c.idea.split(/(?<=\.) /)[0] || c.surface, c });
  for (const t of (x.L.lab?.tickets || []).filter(t => t.status === "answered")) add({ id: t.id, kind: "rule", grp: "stop", t: t.reply?.rule || t.mission, k: t });
  for (const f of (x.L.facts?.rows || []).filter(f => f.state === "ready")) add({ id: `fact${f.id}`, kind: "fact", grp: "judge", t: f.fact, f, at: f.at });
  for (const f of D.finished) add({ id: f.id, kind: "mark", grp: "judge", t: f.ask || f.title, at: f.at, w: f });
  for (const h of D.hands) add({ id: h.id, kind: "hand", grp: "hand", t: h.what, h });
  for (const g of (x.L.setup?.gaps || []).filter(g => !g.have)) add({ id: `gap ${g.what}`, kind: "hand", grp: "hand", t: g.what, h: { ...g, done: "The files are in the folder." } });
  return out.filter(o => !Y.done[o.id]);
}
const GRP = { stop: ["Work stands still", "The Mac waits for your word."], judge: ["Your judgment", "It learns from your yes and no."], hand: ["Your hands", "Only a person at the Mac can do it."] };
const isLater = o => Y.later[o.id] > Date.now();
globalThis.deskCount = x => deskItems(x).filter(o => !isLater(o) && o.grp === "stop").length;

// ---------- small parts
const big2 = (d, a, b, cls = "", dis = "") => `<button class="b dkb ${cls}" ${d} ${dis ? "disabled" : ""}><b>${a}</b><small>${b}</small></button>`;
const chips = (list, d) => `<div class="chips">${list.map(t => `<button type="button" class="chip" ${d}="${x_(t)}">${x_(t)}</button>`).join("")}</div>`;
// The words of the quote, marked where they stand in the passage. Spaces, line ends and dashes may differ.
function marked(text, quote, esc) { const w = String(quote || "").match(/[A-Za-z0-9$%.,]*[A-Za-z0-9][A-Za-z0-9$%.,]*/g) || []; if (w.length > 2) try { const m = new RegExp(w.map(a => a.replace(/^[.,]+|[.,]+$/g, "").replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).filter(Boolean).join("[^A-Za-z0-9$]+"), "i").exec(text); if (m) return `${esc(text.slice(0, m.index))}<mark>${esc(m[0])}</mark>${esc(text.slice(m.index + m[0].length))}`; } catch {} return ""; }
const noteBox = (id, ph) => `<textarea class="f" id="${id}" aria-label="${ph}" placeholder="${ph}"></textarea>`;
const msgY = x => `<p class="dkm" id="dkM" role="status" ${Y.msg ? "" : "hidden"}>${x.esc(Y.msg)}</p>`;

// ---------- one card: what is asked, why, what a yes and a no do
const CARD = {
  gate(o, x) {
    const w = o.w, m = x.MISSIONS.find(m => m.id === w.mission)?.name || w.mission;
    if (w.items) return judge(o, x);
    if (w.asks) return [`It will not guess. ${w.asks.length === 1 ? "Can you tell it?" : "Can you answer these?"}`, "The law, the data or the ask leaves this open. A guess here would look right and be wrong.", `<p><b>The ask:</b> ${x.esc(w.ask)}</p>${w.asks.map((q, i) => `<div class="qa"><p class="say1"><b>${i + 1}.</b> ${x.esc(q)}</p><textarea class="f" data-qa="${i}" aria-label="Your answer"></textarea>${chips(["I do not know. Take the most careful reading and say so in the result.", "Leave this part out."], "data-put")}</div>`).join("")}`,
      big2('data-dk="answers"', "Send my answers", "It writes the specification again with them.", "blu")];
    if (w.spec) return spec(o, x);
    const t = { design: ["Is this the problem you want solved?", "It goes on the shelf. You can run it again and again.", "It writes the brief again with your note."], source: ["May these files join the library?", "They are copied, never moved. Nothing is overwritten.", "The mission ends. The files stay where they are."], tune: ["May it train now?", "It trains on this Mac. It keeps the result only if it wins the exam.", "The mission ends. Nothing changes."], improve: ["May this rule join the playbook?", "Every later mission works with it. You can switch it off.", "It learns from your reason and writes another."] }[w.mission] || ["May it go on?", "The mission takes the next step.", "It takes the last step again with your note."];
    return [t[0], `${m} stopped here on purpose. ${GRP.stop[1]}`, `<p class="say1">${x.esc(w.gate.title)}</p>${w.gate.body ? `<pre class="dkp" tabindex="0">${x.esc(w.gate.body)}</pre>` : ""}${noteBox("dkN", "What should be different? Needed for a no.")}`, big2('data-dk="yes"', "Yes, go on", t[1], "blu") + big2('data-dk="no"', "No, change it", t[2])];
  },
  stopped: (o, x) => ["Shall it go on?", "The Mac or the bridge restarted while this mission worked. What it did is saved.", `<p class="say1">${x.esc(o.w.ask || o.w.title)}</p><p><b>${o.w.done} of ${o.w.of}</b> steps are done. It goes on at the step ${x.esc(x.block(o.w.step)?.name || o.w.step)}.</p>`, big2('data-dk="resume"', "Yes, go on", "It repeats only the step that was cut off.", "blu") + big2('data-dk="stop"', "No, end it", "What it found so far stays on record.")],
  run: (o, x) => spec(o, x),
  change(o, x) {
    const c = o.c, st = c.stats || {}, row = (n, k) => st[k] ? `<tr><td>${n}</td><td>${st[k][0].join(" of ")}</td><td><b>${st[k][1].join(" of ")}</b></td></tr>` : "";
    return ["May this change go live?", `It wants to change its own ${/\.py$/.test(c.surface) ? "code" : "instructions"}. The change passed every test.`, `<p class="say1">${x.esc(c.idea)}</p><p>File: <code>${x.esc(c.surface)}</code>. Against: ${x.esc(c.cluster)}.</p>${(c.edits || []).map(e => `<div class="diff" data-en><del>${x.esc(e.find)}</del><ins>${x.esc(e.replace)}</ins></div>`).join("")}${st.practice ? `<table class="tb"><thead><tr><th>Exam</th><th>Before</th><th>With it</th></tr></thead><tbody>${row("Tasks it should fix", "pilot")}${row("Practice half", "practice")}${row("Half it never saw", "heldout")}</tbody></table>` : `<p>${x.esc(c.why)}</p>`}${c.sent ? `<p class="like">Your answer is on its way: ${c.sent === "approve" ? "yes" : "no"}. The engine takes it after the run it is doing.</p>` : noteBox("dkN", "Why not? Needed for a no. The next change learns from it.")}`,
      c.sent ? "" : big2('data-dk="yes"', "Yes, go live", "Fresh runs test it again. It is taken back when it does not hold.", "blu") + big2('data-dk="no"', "No", "It stays out. Your reason goes into its memory.")];
  },
  rule: (o, x) => ["Shall this rule sit the trial?", "The coach, Claude Code, answered a ticket. Its rule has to pass the same trial as any other.", `<p class="say1">${x.esc(o.k.reply?.rule || "")}</p><p>Stuck on: ${x.esc(o.k.why || o.k.note || "")}</p>`, `<button class="b dkb blu" data-ticket="${o.id}"><b>Test it</b><small>Sealed questions with and without the rule.</small></button>`],
  fact: (o, x) => ["Does the paragraph say this?", "A model wrote the sentence. Your yes makes it gold, and search puts gold first.", `<p class="fx">${x.esc(o.f.fact)}</p><div class="pas" data-en><p>${x.esc(o.f.quote)}</p></div><p><b>${x.esc(o.f.ref)}</b>, page ${o.f.page} <button class="b" data-fgo="${x.esc(o.f.ref)}">Open the paragraph</button></p><p class="row">${CK.map(([k, n]) => o.f.checks[k] == null ? "" : ok1(o.f.checks[k], `✓ ${n}`, `✗ ${n}`)).join("")}</p>${noteBox("dkN", "A note, or leave it empty")}`, big2('data-dk="yes"', "Yes, it says this", "It becomes a gold fact.", "blu") + big2('data-dk="no"', "No", "It is never used.")],
  mark(o, x) {
    const w = o.w, p = Y.picks[o.id] || {}; return ["Is this right?", "The work is finished. Your mark is what it learns from.", `<p><b>You asked:</b> ${x.esc(w.ask || w.title)}</p><div class="md ans" tabindex="0">${x.esc(w.answer)}</div>
      ${w.right.length ? `<h4>Your own points</h4>${w.right.map((t, i) => `<div class="pt ${p[i] === true ? "y" : p[i] === false ? "n" : ""}"><span>${x.esc(t)}${w.own[i]?.met != null ? `<small>The checker says ${w.own[i].met ? "yes" : "no"}. ${x.esc(w.own[i].why)}</small>` : ""}</span><span class="row"><button class="b" data-pick="${i}" data-v="1" aria-pressed="${p[i] === true}">Right</button><button class="b" data-pick="${i}" data-v="0" aria-pressed="${p[i] === false}">Wrong</button></span></div>`).join("")}` : ""}
      ${w.sources.length ? `<details><summary>${w.sources.length} sources</summary>${w.sources.map(s => `<p><b>[${s.id}]</b> ${x.esc(short2(s.ref))}</p><div class="pas" data-en><p>${x.esc(s.text)}</p></div>`).join("")}</details>` : ""}${noteBox("dkN", "What is wrong? Needed when it is wrong.")}`, big2('data-dk="yes"', "It is right", "It counts as proof.", "blu") + big2('data-dk="no"', "It is wrong", "Your reason joins what it learns from.")];
  },
  hand(o, x) {
    const h = o.h, f = h.file; return [h.what, h.why, f ? `<ol class="do"><li>Open <b>Finder</b> on the Mac and click <b>AI_DATA</b> at the left.</li><li>Double-click <code>${f}</code> <button class="b" data-fcopy="/Volumes/AI_DATA/${f}">Copy the path</button></li><li>Wait until the window says it is done, then close it.</li></ol>` : h.how ? `<ol class="do"><li>Open <a href="${x.esc(h.where)}" target="_blank" rel="noopener noreferrer">${x.esc(h.where)}</a></li><li>${x.esc(h.how)}</li><li>The folder: <code>/Volumes/AI_DATA/${DFM}/${x.esc(h.folder)}</code> <button class="b" data-fcopy="/Volumes/AI_DATA/${DFM}/${x.esc(h.folder)}">Copy the path</button></li></ol>` : `<p class="say1">One button does it. It takes some minutes.</p><div class="md" id="tO" role="status" hidden></div>`,
      (h.job ? `<button class="b dkb blu" data-tjob='${x.esc(JSON.stringify(h.job))}' ${x.L.write ? "" : "disabled"}><b>${h.button}</b><small>${h.done}</small></button>` : big2('data-act="syncnow"', "I did it, look again", `Nobody ticks this by hand. <span>Done when:</span> <span>${x_(h.done)}</span>`, "blu"))];
  },
};
// Many facts or rows, judged one by one. The choice for each is kept until you send them all.
function judge(o, x) {
  const w = o.w, P = Y.picks[o.id] ||= {}, I = w.items, n = I.filter(i => i.id in P).length, cur = I.find(i => i.id === Y.fid) || I.find(i => !(i.id in P)) || I[0], k = I.indexOf(cur), c = v => I.filter(i => P[i.id] === v).length, rows = w.mission === "teach", txt = w.texts?.[cur.ref], hit = txt && marked(txt, cur.quote, x.esc), clear = I.filter(i => i.ok && !(i.id in P)).length;
  return [rows ? "Is this a good question with the right answer?" : "Does the page say this?", rows ? "What you keep trains and tests the finance model." : "Each fact you accept joins the ledger. The next run starts from it.", `<div class="jd"><ol class="fl2" aria-label="All of them">${I.map((i, j) => `<li><button data-fid2="${i.id}" class="${P[i.id] === true ? "y" : P[i.id] === false ? "n" : i.id in P ? "u" : ""}" aria-current="${i === cur}" title="${x.esc(i.fact)}">${j + 1}${i.ok ? "" : "!"}</button></li>`).join("")}</ol>
    <p class="fx">${x.esc(cur.fact)}</p>${cur.value ? `<p>${rows ? "Answer" : "Value"}: <b>${x.esc(cur.value)}</b>${cur.period ? `, ${x.esc(cur.period)}` : ""}${cur.set === "exam" ? ' <span class="pill built">For the sealed exam</span>' : ""}</p>` : ""}${cur.ok ? "" : `<p class="like"><b>The checker doubts it.</b> ${x.esc(cur.why)}</p>`}
    <div class="pas" data-en tabindex="0">${hit ? `<p>${hit}</p>` : `<p><mark>${x.esc(cur.quote)}</mark></p>`}</div><p class="src"><b>${x.esc(short2(cur.ref))}</b> ${pgOf(cur.ref)}</p></div>`,
    `<div class="three"><button class="b dkb ok" data-pick="${cur.id}" data-v="1" aria-pressed="${P[cur.id] === true}"><b>Right</b><small>Key 1</small></button><button class="b dkb no" data-pick="${cur.id}" data-v="0" aria-pressed="${P[cur.id] === false}"><b>Wrong</b><small>Key 2</small></button><button class="b dkb" data-pick="${cur.id}" data-v="" aria-pressed="${cur.id in P && P[cur.id] === null}"><b>Not sure</b><small>Key 3</small></button></div>
    <div class="sum"><div class="br" style="height:9px;flex:1 1 100%"><b style="width:${n / I.length * 100}%;background:var(--ok)"></b></div><span><b>${n} of ${I.length}</b> judged: ${c(true)} right, ${c(false)} wrong, ${c(null)} not sure</span>${clear && n < I.length ? `<button class="b" data-dk="clear">Mark the ${clear} that nobody doubts as right</button>` : ""}<button class="b ${n === I.length ? "blu" : ""}" data-dk="send" ${c(true) ? "" : "disabled"}>${n === I.length ? "Send my answers" : `Send now, leave ${I.length - n} out`}</button><button class="b" data-dk="again">Send it back</button></div>${Y.edit === "again" ? `<div class="row bk">${noteBox("dkN", "Where should it look instead?")}<button class="b red" data-dk="no">Send it back</button></div>` : ""}`];
}
// A specification in parts a person can judge: the job, what counts as done, what was assumed.
function spec(o, x) {
  const w = o.w, s = w.spec || {}, P = Y.picks[o.id] ||= {}, bad = Object.values(P).filter(v => v === false).length, li = (l, k, no) => l.map((t, i) => `<div class="pt ${P[k + i] === false ? "n" : ""}"><span>${x.esc(t)}</span><button class="b" data-pick="${k}${i}" data-v="0" aria-pressed="${P[k + i] === false}">${no}</button></div>`).join("");
  return ["Did it understand you?", "Nothing is built yet. This is the cheapest moment to correct it.", `<p><b>You asked:</b> ${x.esc(w.ask)}</p><p class="say1"><b>It understood:</b> ${x.esc(s.summary || s.title || "")}</p>${s.assumes?.length ? `<h4>It assumed this without asking you</h4>${li(s.assumes, "a", "Not so")}` : ""}${s.checks?.length ? `<h4>It will call it done only when</h4>${li(s.checks, "c", "Wrong")}` : ""}${s.asks?.length ? `<h4>It is not sure about</h4><ul>${s.asks.map(t => `<li>${x.esc(t)}</li>`).join("")}</ul>` : ""}<details><summary>The whole specification</summary><pre class="dkp">${x.esc(w.gate.body)}</pre></details>${noteBox("dkN", "Anything else to change? A no needs a note or a mark above.")}`,
    big2('data-dk="yes"', "Yes, build it", bad ? `You marked ${bad} as wrong. Send it back instead.` : "It writes the code and tests it against these points.", "blu", bad) + big2('data-dk="no"', "No, change it", "It writes the specification again with your marks and your note.")];
}

function deskNow(x) {
  const all = deskItems(x), now = all.filter(o => !isLater(o)), late = all.length - now.length, cur = now.find(o => o.id === Y.id) || now[0], D = x.L.desk, i = now.indexOf(cur);
  if (!cur) return `<div class="calm"><h3>Nothing needs you.</h3><p class="say1">${x.L.on ? "The Mac works on its own. This page fills when it needs a judgment or a pair of hands." : "This page has no reading from the Mac yet. Press Sync now at the top."}</p>${x.L.on ? `<div class="row"><button class="b blu big1" data-dtab="ask">Ask for something new</button>${late ? `<button class="b big1" data-dk="wake">Show the ${late} you put off</button>` : ""}</div>` : ""}${D?.log?.length ? `<h4>What you decided lately</h4><ul class="land">${D.log.slice(0, 8).map(l => `<li><b>${x.esc(l.text)}</b><span>${ago(l.at)}</span></li>`).join("")}</ul>` : ""}${msgY(x)}</div>`;
  Y.id = cur.id; const [q, why, bodyH, foot] = CARD[cur.kind](cur, x), noSend = x.L.write ? "" : `<p class="dkm">The site cannot send answers right now.</p>`;
  return `<div class="dk2"><nav class="dkq" aria-label="What waits">${Object.entries(GRP).map(([g, [n]]) => { const l = now.filter(o => o.grp === g); return l.length ? `<h4>${n} <span>${l.length}</span></h4>${l.map(o => `<button data-did="${x.esc(o.id)}" aria-current="${o === cur}"><b>${x.esc(o.t)}</b>${o.at ? `<small>${ago(o.at)}</small>` : ""}</button>`).join("")}` : ""; }).join("")}${late ? `<button class="lt" data-dk="wake">Show the ${late} you put off</button>` : ""}</nav>
  <article class="dkc"><div class="dkh"><span class="k">${i + 1} of ${now.length}. ${GRP[cur.grp][0]}</span><h3>${q}</h3><p>${why}</p></div><div class="dkbd">${bodyH}</div><footer>${msgY(x)}${noSend}<div class="foot">${foot}<button class="b dkb lt" data-dk="later"><b>Later</b><small>Back tomorrow</small></button></div></footer></article></div>`;
}

// ---------- ask: a vague wish becomes an ask that cannot be misread
const ASKK = {
  answer: ["A cited answer", "Minutes", "What does the FMR say about using expired funds for a within-scope change?", ["Every number has its paragraph", "It names the edition in force", "It says when the sources do not answer it", "It lists the exceptions"], 10],
  script: ["A tested script", "10 to 30 minutes", "Read the SF-133 file I name and write one CSV line for each account with its obligations and outlays.", ["The totals equal the totals in the file", "It opens in Excel without a warning", "A broken line is reported, never skipped", "Amounts are exact to the cent"], 20],
  solve: ["Facts for a project", "10 to 60 minutes", "Only fiscal years 2019 to 2024.", ["Every value has a page", "Requested and enacted are kept apart", "The newest budget wins, and the older one is named"], 0],
  design: ["A new project", "Minutes", "Track every GAO recommendation on contract closeout and whether it was done.", ["It names the documents it needs", "It can be run again next year"], 20],
};
const WHERE = ["The FMR edition in force", "Budget justification books", "Statutes and NDAAs", "GAO and DoD IG reports", "OMB and Treasury guidance"];
function askWords() { const a = Y.ask, r = a.right.map(t => t.trim()).filter(Boolean); return { r, brief: { ...(r.length ? { right: r } : {}), ...(a.example.trim() ? { example: a.example.trim() } : {}), ...(a.where.trim() ? { where: a.where.trim() } : {}), ...(a.never.trim() ? { never: a.never.trim() } : {}) } }; }
function askGauge(x) {
  const a = Y.ask, K = ASKK[a.kind], { r, brief } = askWords(), n = a.text.trim().length, okA = a.kind === "solve" || n >= K[4], L4 = [[okA, "It says what you want", `At least ${K[4]} letters`], [r.length > 0, "It says when it is right", "This becomes its test"], [!!brief.example, "It has one example with a known answer", "The surest way to be understood"], [!!brief.where, "It says where to look", "Saves a round of searching"]];
  return `<h4>What they get</h4><div class="pre">${a.text.trim() ? `<p>${x.esc(a.text.trim())}</p>` : `<p>${a.kind === "solve" ? "The whole project." : "Your words appear here."}</p>`}${r.length ? `<p><b>Right only when</b></p><ul>${r.map(t => `<li>${x.esc(t)}</li>`).join("")}</ul>` : ""}${brief.example ? `<p><b>Example:</b> ${x.esc(brief.example)}</p>` : ""}${brief.where ? `<p><b>Look first in:</b> ${x.esc(brief.where)}</p>` : ""}${brief.never ? `<p><b>Must not happen:</b> ${x.esc(brief.never)}</p>` : ""}${x.L.desk?.rules?.some(q => q.on) ? `<p><b>And your standing rules</b></p>` : ""}</div>
  <ul class="rdy">${L4.map(([v, t, h], i) => `<li class="${v ? "y" : ""}"><i>${v ? "✓" : i + 1}</i><span><b>${t}</b>${v ? "" : `<small>${h}</small>`}</span></li>`).join("")}</ul><div class="foot">${big2('data-dk="start"', "Start now", okA ? "Only the first line is needed. Each further one saves a round." : "Say what you want first.", "blu", !okA || !x.L.write)}${big2('data-dk="queue"', "With the next sync", "It goes out with the hourly sync.", "", !okA || !x.L.on)}</div>`;
}
function deskAsk(x) {
  const a = Y.ask, K = ASKK[a.kind];
  return `<div class="dk3"><div class="askf"><div class="kinds" role="group" aria-label="What do you want back?">${Object.entries(ASKK).map(([k, v]) => `<button data-kind="${k}" aria-pressed="${a.kind === k}"><b>${v[0]}</b><small>${v[1]}</small></button>`).join("")}</div>
  ${a.kind === "solve" ? `<label class="q1"><b>Which project?</b><select class="f" id="akS">${x.SOL.map(s => `<option value="${x.esc(s.id)}" ${s.id === a.sol ? "selected" : ""}>${x.esc(s.name)}</option>`).join("")}</select></label>` : ""}
  <label class="q1"><b>${a.kind === "solve" ? "A focus for this run, or leave it empty" : "What do you need?"}</b><textarea class="f" data-ak="text" maxlength="2000" placeholder="${x_(K[2])}">${x.esc(a.text)}</textarea></label>
  <div class="q1"><b>When will you call it right?</b>${(a.right.at(-1)?.trim() && a.right.length < 6 ? [...a.right, ""] : a.right).map((t, i) => `<input class="f" data-ak="right" data-i="${i}" maxlength="220" value="${x.esc(t)}" aria-label="Point ${i + 1}" placeholder="${i ? "One more, or leave it empty" : x_(K[3][0])}">`).join("")}${chips(K[3].filter(t => !a.right.includes(t)), "data-right")}</div>
  <div class="q2"><label class="q1"><b>One example with a known answer</b><input class="f" data-ak="example" maxlength="500" value="${x.esc(a.example)}" placeholder="FY 2013 full funding must come out as FY 2013"></label><label class="q1"><b>What must not happen?</b><input class="f" data-ak="never" maxlength="300" value="${x.esc(a.never)}" placeholder="A figure without a source"></label></div>
  <div class="q1"><b>Where should it look first?</b><input class="f" data-ak="where" maxlength="200" value="${x.esc(a.where)}" aria-label="Where should it look first?">${chips(WHERE.filter(t => t !== a.where), "data-where")}</div></div>
  <aside class="askp" id="akP">${msgY(x)}${askGauge(x)}</aside></div>`;
}

// ---------- goal: one from you, everything else is its own job
const LOOP9 = ["Measure", "Find the weakest", "List the options", "Choose", "Change itself", "Test", "Keep or undo", "Remember", "Raise the bar"];
const val2 = (v, g) => v == null ? "not yet" : g.target <= 1 && g.id !== "G7" && !Number.isInteger(g.target) || g.id === "G6" || g.id === "G10" || g.id === "G2" ? `${Math.round(v * 100)}%` : String(v);
function loopAt(e) { const n = e?.now || ""; return !e?.running ? -1 : /measuring|exam|practice half|pilot|probation/.test(n) ? (/measuring/.test(n) ? 0 : 5) : /writing/.test(n) ? 4 : 0; }
const PST = { open: "o", "worked round": "y", "closed from here": "s", "for the coach": "s" };
// What has to hold for the goal, and the root problems under each part. The benchmarks are gauges on it. State and counts come from code (apps/evolve/e/tree.py).
function goalTree(x, G, gRow) {
  const T = G.tree, by = Object.fromEntries(G.list.map(g => [g.id, g])), on = T.on, dflt = on ? "C1" : T.claims.reduce((a, c) => ((c.stands ?? 2) < (a.stands ?? 2) ? c : a)).id, at = T.claims.some(c => c.id === Y.g) ? Y.g : T.claims.find(c => c.gauges.includes(Y.g))?.id || (Y.g === "-" ? "" : dflt), V = Object.fromEntries(T.views.map(v => [v.id, v.name])), n = Object.values(G.ideas).reduce((a, b) => a + b, 0);
  return `<h4 class="it">${IT} What has to hold <span>all five, or the goal does not</span></h4><div class="bn tr">${T.claims.map(c => {
    const o = at === c.id, w = by[c.weakest];
    return `<div class="cl ${o ? "o" : ""}"><button class="ch" data-dg="${c.id}" aria-expanded="${o}"><b>${x.esc(c.name)}</b><i class="br"><b style="width:${Math.max(2, Math.round((c.stands || 0) * 100))}%"></b></i><small>${w ? (w.met ? "holds" : `<span>held back by</span> <span>${x.esc(w.name)}</span>`) : ""}</small></button>${o ? `<div class="pr">${c.problems.filter(p => p.state !== "holds").map(p => `<article class="${PST[p.state] || ""}"><h5><span>${x.esc(p.name)}</span> <em>${x.esc(p.state)}</em></h5><p>${x.esc(p.root)}</p><p class="rc">${x.esc(p.say)}</p>${p.routes.length ? `<p class="rt"><b>Tried:</b> ${p.routes.slice(-4).map(r => `<span>${x.esc(V[r.view] || r.view)}</span> <i>${x.esc(r.verdict || "not judged")}</i>`).join(" · ")}</p>` : ""}</article>`).join("")}${c.problems.some(p => p.state === "holds") ? `<p class="rc okp"><b>No trouble now:</b> ${c.problems.filter(p => p.state === "holds").map(p => `<span title="${x.esc(p.say)}">${x.esc(p.name)}</span>`).join(" · ")}</p>` : ""}<div class="ql"><b>Gauges</b>${c.gauges.map(i => by[i]).filter(Boolean).map(gRow).join("")}</div></div>` : ""}</div>`; }).join("")}</div>
  ${on ? `<p class="ft"><b>Working on:</b> <span>${x.esc(on.name)}</span> · <span>${on.count} failed runs</span> · <span>${n} ideas so far</span> · <span>${T.shelf.length} cures on the shelf</span></p>` : ""}<p class="ft">It raises a bar it has held for a week and can add a benchmark. It can never lower one.</p>`;
}
function deskGoal(x) {
  const D = x.L.desk, G = D?.goals; if (!G?.list?.length) return `<div class="calm"><h3>The goal is on the Mac.</h3><p>It shows here once the newer bridge is installed.</p></div>`;
  const C = G.compass, by = {}; for (const g of G.list) (by[g.quality] ||= []).push(g); const open = G.list.find(g => g.id === Y.g), W = new Set((C?.weakest || []).slice(0, 3).map(w => w.id));
  const gRow = g => { const f = g.value == null ? 0 : g.less ? (g.met ? 1 : Math.min(1, g.value)) : g.target ? Math.min(1, g.value / g.target) : 1; return `<button data-dg="${g.id}" aria-expanded="${Y.g === g.id}" class="${g.met ? "y" : `${W.has(g.id) ? "w" : ""} ${g.less ? "ls" : ""}`}"><span>${x.esc(g.name)}</span><i class="br"><b style="width:${Math.max(g.value == null ? 0 : 2, f * 100)}%"></b></i><em>${val2(g.value, g)}</em><small>bar ${val2(g.target, g)}${g.raised ? ` ▲${g.raised}` : ""}</small></button>${Y.g === g.id ? `<div class="gd1"><p>${x.esc(g.why)}</p><p><b>From the record:</b> ${x.esc(g.say || "no reading yet")}</p>${g.next ? `<p><b>Next:</b> <span>${x.esc(g.next.title)}</span> <span>(${x.esc(g.next.say)})</span></p>` : ""}</div>` : ""}`; };
  return `<div class="dkg"><div class="one1"><span class="k">${ME} The one goal, set by you</span>${Y.edit === "purpose" ? `<textarea class="f" id="dkG" aria-label="The goal" maxlength="600">${x.esc(G.purpose)}</textarea><div class="row"><button class="b blu" data-dk="purpose">Keep it</button><button class="b" data-dk="noedit">Leave it as it was</button></div>` : `<p>${x.esc(G.purpose)}</p><button class="b" data-edit="purpose">Change it</button>`}${msgY(x)}</div>
  <div class="gg"><section>${G.tree ? goalTree(x, G, gRow) : `<h4 class="it">${IT} Its own benchmarks <span>${G.list.filter(g => g.met).length} of ${G.list.length} held</span></h4><div class="bn">${Object.entries(G.qualities).filter(([q]) => by[q]).map(([q, say]) => `<div class="ql"><b title="${x.esc(say)}">${q === "memory" ? "Remembering" : x.esc(q[0].toUpperCase() + q.slice(1))}</b>${by[q].map(gRow).join("")}</div>`).join("")}</div><p class="ft">It raises a bar it has held for a week and can add a benchmark. It can never lower one.</p>`}</section>
  <section><h4 class="it">${IT} Which way it goes, and why</h4>${C ? `<p class="wk"><b>Weakest now:</b> ${C.weakest.slice(0, 3).map(w => `<span>${x.esc(w.name)}</span>`).join(" · ") || "every bar is held"}</p><p class="like"><b>It chose:</b> <b>${x.esc(C.options.find(o => o.id === C.choice)?.name || "")}</b>. ${x.esc(C.why)}${C.foresight.n ? ` So far it expected ${C.foresight.expected} of ${C.foresight.n} changes to help, and ${C.foresight.came} did.` : ""}</p><table class="op"><thead><tr><th>Option</th><th>Helps</th><th>Worked</th><th>Hours</th></tr></thead><tbody>${C.options.filter(o => !o.beside).sort((a, b) => (b.id === C.choice) - (a.id === C.choice) || !!a.no - !!b.no).map(o => `<tr class="${o.id === C.choice ? "on" : o.no ? "off" : ""}"><td><b>${x.esc(o.name)}</b>${o.id === C.choice ? ' <span class="pill done">chosen</span>' : ""}${o.no ? `<small><span>Not now:</span> <span>${x.esc(o.no)}</span></small>` : o.what ? `<small>${x.esc(o.what)}</small>` : ""}</td><td>${o.gain ? `${Math.round(o.gain * 100)}%` : ""}</td><td>${o.past ? `${o.past[0]} of ${o.past[1]}` : ""}</td><td>${o.no && !o.hours ? "" : o.hours || ""}</td></tr>`).join("")}</tbody></table>` : `<p>Its first choice shows here after the next reading of the engine. It is being asked for one now.</p>`}
  <label class="q1"><b>Something it should put first? You can leave this empty.</b><span class="row nw"><input class="f" id="dkD" maxlength="600" value="${x.esc(G.direction)}" placeholder="Work for CVN 79 comes first"><button class="b" data-dk="direction">Tell it</button></span></label></section></div></div>`;
}

// ---------- proof: values no model wrote
const KD = { total: "Total ship estimate, by budget", part: "The parts, newest budget", ap: "Advance procurement", ff: "Later full funding" };
function deskProof(x) {
  const K = x.L.desk?.key; if (!K?.slots?.length) return `<div class="calm"><h3>The answer key is not built yet.</h3><p class="say1">Plain code finds 30 CVN 79 values in the budget books and proves each one with the sums of its own table. No model takes part.</p>${btnOf({ job: ["key.prepare", {}], label: "Build it" }, x)}${msgBox(x)}</div>`;
  const s = K.slots.find(a => a.id === Y.slot), mine = K.slots.filter(a => a.by === "owner").length, P = s && Y.png[s.id], sc = K.score, by = {}; for (const a of K.slots) (by[a.kind] ||= []).push(a);
  return `<div class="dkp3"><nav class="ks" aria-label="The 30 values">${Object.entries(by).map(([k, l]) => `<h4>${KD[k]}</h4><div>${l.map(a => `<button data-slot="${a.id}" aria-current="${a.id === Y.slot}" class="${a.by === "owner" ? (a.agrees ? "me" : "df") : a.by ? "y" : ""}" title="${x.esc(a.label)}">${k === "total" ? `FY ${a.book}` : k === "part" ? `<span>${x.esc(a.label)}</span>` : `FY ${a.id.split("-").pop()}`}<i>${a.by === "owner" ? (a.agrees ? " ✓✓" : " ≠") : a.by ? " ✓" : ""}</i></button>`).join("")}</div>`).join("")}</nav>
  <article class="kc">${s ? `<span class="k">Budget of FY ${s.book}, page ${s.page}</span><h3>What number stands in the red frame?</h3><p><b>${x.esc(s.label)}</b>, ${x.esc(K.ship)}, <span>in millions of dollars</span></p><div class="kp">${P?.png ? `<img src="data:image/png;base64,${P.png}" alt="The table of the budget book with one line marked">` : `<p>${x.esc(P?.error || "Getting the page from the Mac…")}</p>`}</div><form class="row nw" data-form="key"><input class="f kn" name="typed" inputmode="decimal" autocomplete="off" aria-label="The number" value="${x.esc(Y.typed)}" placeholder="Type what you see"><button class="b blu big1" ${x.L.write ? "" : "disabled"}>${Y.twice === s.id ? "I am sure" : "Compare"}</button><button type="button" class="b big1" data-dk="another">Another one</button></form>${msgY(x)}${s.proof ? `<p class="ft"><b>Its proof without you:</b> ${x.esc(s.proof)}</p>` : ""}`
    : `<div class="big">${[[`${K.n} of ${K.need}`, "values in the CVN 79 answer key"], [mine, "also read by you"], [sc ? `${sc.right} of ${sc.n}` : "none", sc ? "found right by the last run" : "run has been held against it"]].map(([a, b]) => `<div><strong>${a}</strong>${b}</div>`).join("")}</div><h3>You do not have to fill this.</h3><p class="say1">Plain code read the values from the budget books. The tables prove them: the parts add up to the printed total, and the total less every line under it gives the printed net. No model saw the key, so no model can write toward it.</p><p class="say1">Do you trust it? Test it the way an auditor would: read a few lines yourself. Two readers who agree are better than one.</p><div class="row"><button class="b blu big1" data-dk="another">Give me one to read</button></div>${msgY(x)}`}</article></div>`;
}

// ---------- limits
const FORW = { all: "Everybody", lead: "Who plans searches", worker: "Who reads and codes", expert: "Who answers", script: "Scripts" };
function deskLimits(x) {
  const D = x.L.desk, G = D?.goals, e = D?.engine, ap = x.L.lab?.autopilot || {}; if (!G) return deskGoal(x); const w = x.L.write ? "" : "disabled", sw = (d, on, t, a, b) => `<div class="sw"><button ${d} role="switch" aria-checked="${!!on}" aria-label="${t}" ${w}><i></i></button><span><b>${t}</b><small>${on ? a : b}</small></span></div>`;
  return `<div class="dkl"><section><h4>${ME} What it may do alone</h4>${sw('data-mode="text"', G.modes.text === "auto", "Change its own instructions and skills", "A change goes live once it passes every test. It is taken back when it does not hold.", "Each change waits for your yes.")}${sw('data-mode="code"', G.modes.code === "auto", "Change its own Python code", "The same tests, and the change runs in a cage first. One commit each, with the old version kept.", "Each change waits for your yes.")}${sw('data-eng', !e.stopped, "Improve itself", e.running ? `Working now: ${x.esc(e.now)}` : e.nightly ? "It works every night from 10 PM." : "It works when somebody starts it.", "Stopped. Nothing changes until you allow it again.")}${sw('data-auto', ap.on, "Write study cards in the evening", `Each day at ${ap.hour ?? 21}:00.`, "Off.")}
  <div class="row">${e.running || e.stopped ? "" : `<button class="b" data-tjob='["evolve.shift",{"minutes":120}]' ${w}>Improve for two hours now</button>`}</div><div class="md" id="tO" role="status" hidden></div>${msgY(x)}
  <h4>Nobody can switch these off here</h4><ul class="nv">${G.never.map(t => `<li>It will never ${x.esc(t)}.</li>`).join("")}</ul></section>
  <section><h4>${ME} Your standing rules <span>${D.rules.filter(r => r.on).length} on</span></h4><p>One sentence each. Every mission reads them before it starts.</p><form class="row nw" data-form="rule"><input class="f" name="text" required minlength="10" maxlength="240" placeholder="Never mix requested and enacted amounts." aria-label="A new rule"><select class="f" name="for" aria-label="Who has to follow it">${Object.entries(FORW).map(([k, n]) => `<option value="${k}">${n}</option>`).join("")}</select><button class="b blu" ${w}>Add</button></form>
  ${D.rules.length ? `<ul class="rl">${D.rules.map(r => `<li class="${r.on ? "" : "off"}">${sw(`data-rl="${r.id}"`, r.on, x.esc(r.text), FORW[r.for], "Off")}<button class="b" data-rd="${r.id}" ${w}>Remove</button></li>`).join("")}</ul>` : chips(["Never use a figure without its page.", "Keep requested, enacted and actual amounts apart.", "Prefer the newest edition and name the older one.", "Say what is missing before you say what you found."], "data-rule1")}</section></div>`;
}

// ---------- watch: the orchestrator (bridge/kh_conductor.py). What it saw, what it did, and whether that helped
const WK = { mission: "A mission stopped", loss: "Facts were lost", strange: "Unlike its own past", stuck: "No sign of life", job: "A job failed", service: "A service is silent", sign: "A regular record is late", log: "A fault in a log" };
const WM = { wait: "Waited ten minutes", resume: "Went on with the mission", smaller: "Went on in smaller parts", services: "Started the services", again: "Ran it again", rejob: "Ran the job again", ticket: "Wrote a ticket for the coach", owner: "Left it to you" };
const WS = { open: "New", tried: "Checking whether it helped", solved: "Solved", gone: "Went away by itself", ticket: "The coach has it", owner: "Needs you" };
const WB = { known: "known remedy", learned: "learned here", model: "chosen by a local model", rule: "fixed rule" };
function deskWatch(x) {
  const W = x.L.desk?.watch, mv = m => String(m).split("+").map(k => `<span>${WM[k] || k}</span>`).join(" + "), own1 = c => ["loss", "strange", "stuck"].includes(c.kind) ? "" : "data-en";
  if (!W) return `<div class="calm"><h3>The conductor is not installed yet.</h3><p class="say1">It comes with the next bridge.</p></div>`;
  const late = !W.at || x.L.desk.at - W.at > 1500, n = W.week || {}, w = x.L.write ? "" : "disabled";
  return `<div class="dkl"><section><h4>${IT} It handles trouble</h4><div class="sw"><button data-watch role="switch" aria-checked="${!!W.on}" aria-label="Handle trouble by itself" ${w}><i></i></button><span><b>Handle trouble by itself</b><small>${W.on ? "It looks once a minute, acts, and checks whether it helped." : "It looks and does nothing."}</small></span></div>
  <p>${late ? "<b>No sign of life in the last reading.</b>" : `<span>Last look</span>: <span>${ago(W.at)}</span>`}${W.blind ? ` <b>It cannot see:</b> <span data-en>${x.esc(W.blind)}</span>` : ""}</p>
  <h4>Last seven days</h4><ul class="nv">${[["solved", "Solved by itself"], ["gone", "Went away by itself"], ["open", "At work"], ["ticket", "With the coach"], ["owner", "Needs you"]].map(([k, t]) => `<li><b>${n[k] || 0}</b> <span>${t}</span></li>`).join("")}</ul>
  <h4>What it learned</h4>${W.learned?.length ? `<ul class="nv">${W.learned.map(r => `<li><b>${WK[r.kind] || r.kind}</b> <span data-en>${x.esc(r.sig)}</span><br><span>${mv(r.move)}</span>: <span>helped ${r.yes} of ${r.yes + r.no} times</span></li>`).join("")}</ul>` : "<p>Nothing yet. It starts with the remedies it was given.</p>"}
  <h4>Never</h4><p>It approves nothing, deletes nothing, changes no code and no exam, and leaves alone what you stopped.</p></section>
  <section><h4>${IT} What it saw</h4>${W.cases?.length ? W.cases.map(c => `<details ${c.state === "owner" ? "open" : ""}><summary><b>${WS[c.state] || c.state}</b>: <span>${WK[c.kind] || c.kind}</span>, <span data-en>${x.esc(c.where)}</span>, <span>${ago(c.at)}</span></summary><p ${own1(c)}>${x.esc(c.text)}</p>${c.cause ? `<p><b>Likely cause</b>: <span data-en>${x.esc(c.cause)}</span></p>` : ""}<ol>${c.tries.map(t => `<li><b>${mv(t.move)}</b> (<span>${WB[t.by] || t.by}</span>)${t.result ? `: <span>${t.result === "helped" ? "helped" : t.result === "did not help" ? "did not help" : "could not be done"}</span>` : ""}</li>`).join("")}</ol></details>`).join("") : "<p>Nothing went wrong since it started.</p>"}</section></div>`;
}

// ---------- knows: the picture of the field (bridge/kh_atlas.py). What should exist, what was read, what is missing, what it learned by itself
const KS = { here: "In the library", missing: "Not in the library", tables: "Held as tables, asked by plain code", unknown: "Not checked", raw: "Downloaded, read from the raw store" }, KG = { request: "Requested", enacted: "Enacted", executed: "Spent or owed", estimate: "Estimated", contract: "Contracted", audit: "Checked by others", rule: "Rules" };
function deskKnows(x) {
  const A = x.L.desk?.atlas, W = A?.worlds || [], S = W.flatMap(w => w.subjects.map(s => ({ ...s, w }))).sort((a, b) => (b.at || 0) - (a.at || 0)), ul = l => `<ul class="nv">${l.map(t => `<li>${t}</li>`).join("")}</ul>`;
  if (!A) return `<div class="calm"><h3>It has no picture of the field yet.</h3><p class="say1">It comes with the next bridge.</p></div>`;
  return `<div class="dkl"><section><h4>${IT} The field</h4>${W.map(w => `<p><b data-en>${x.esc(w.name)}</b></p>${ul([`<b>${w.records}</b> <span>kinds of record it was given</span>`, `<b>${w.terms}</b> <span>short forms it learned, each from the page that defines it</span>`])}${w.latest.length ? `<details><summary>The newest short forms</summary><ul class="nv" data-en>${w.latest.map(t => `<li><b>${x.esc(t.s)}</b>: ${x.esc(t.means)}<br><small>${x.esc(t.ref)}</small></li>`).join("")}</ul></details>` : ""}`).join("")}
  <h4>How it uses it</h4><p>Before a mission it lists what should exist. What was never opened becomes a search. Every number says what it is. A guess is only a search until a page confirms it.</p>${selfOn(x)}${casesOn(x)}${booksOn(x)}${chainsOn(x)}</section>
  <section><h4>${IT} What it works on</h4>${S.length ? S.map((s, i) => `<details ${i ? "" : "open"}><summary><b data-en>${x.esc(s.names[0])}</b>, <span>${s.runs} missions</span></summary>
    ${s.picture.length ? `<ul class="nv">${s.picture.map(r => `<li><b>${x.esc(r.name)}</b><br><span>${KG[r.stage] || r.stage}</span>. <span>${KS[r.state]}</span>. <span>${r.cards ? `${r.cards} cards read` : "None read"}</span></li>`).join("")}</ul>` : ""}
    ${Object.keys(s.parts).length ? `<h4>Versions</h4><ul class="nv" data-en>${Object.entries(s.parts).map(([p, v]) => `<li><b>${x.esc(p)}</b>: ${x.esc((v.services || []).join(", ") || "?")} (${v.cards})</li>`).join("")}</ul>` : ""}
    ${s.keys.length ? `<h4>Keys it found</h4><ul class="nv" data-en>${s.keys.map(k => `<li><b>${k.n}</b> ${x.esc(k.name)}</li>`).join("")}</ul>` : ""}
    ${s.surprises.length ? `<h4>Does not fit the picture</h4><ul class="nv" data-en>${s.surprises.map(f => `<li>${x.esc(f.text)}<br><small>${x.esc(f.why)}, ${x.esc(f.ref)}</small></li>`).join("")}</ul>` : ""}
    ${s.learned.length ? `<h4>Guesses a page confirmed</h4><ul class="nv" data-en>${s.learned.map(g => `<li>${x.esc(g.what)}<br><small>${x.esc(g.ref)}</small></li>`).join("")}</ul>` : ""}
    ${s.open.length ? `<h4>It still wonders about</h4><ul class="nv" data-en>${s.open.map(g => `<li>${x.esc(g)}</li>`).join("")}</ul>` : ""}</details>`).join("") : "<p>Nothing yet. The next mission fills this.</p>"}</section></div>`;
}

// ---------- what it learned about the accounting files A, B and C (bridge/kh_ledger.py)
const booksOn = x => { const B = x.L.desk?.books; if (!B?.lines) return ""; const bad = B.lines.filter(l => !l.ok), ok = B.lines.filter(l => l.ok), ul = l => `<ul class="nv" data-en>${l.map(t => `<li>${x.esc(t.text || t)}</li>`).join("")}</ul>`;
  return `<h4>${IT} The accounting files, A, B and C</h4><p>It studied them row by row. A model fills in a form, plain code adds.</p>${B.proof ? `<p data-en>${x.esc(B.proof)}</p>` : ""}${bad.length ? `<p><b>Needs a look</b></p>${ul(bad)}` : ""}<details><summary>What it knows about them</summary>${ul(ok)}</details>${B.new.length ? `<details open><summary>New since the last files</summary>${ul(B.new)}</details>` : ""}`; };

// ---------- the picture it has of itself (bridge/kh_self.py)
const selfOn = x => { const S = x.L.desk?.self; if (!S) return ""; const li = l => `<ul class="nv" data-en>${l.map(t => `<li>${x.esc(t)}</li>`).join("")}</ul>`, pc = v => Math.round(100 * v);
  return `<h4>${IT} What it knows about itself</h4><p>It keeps one list of all problems, chooses the next one, writes down what it expects, and compares that with what came.</p>${li(S.say)}
  <details open><summary>Its problems, the next one first</summary><ul class="nv">${S.board.map(b => `<li><b data-en>${x.esc(b.name)}</b> ${b.from === "found" ? "<span>Found by itself</span>. " : ""}<b>${pc(b.share)}%</b> <span>answered</span>${b.not_now ? `<br><small data-en>${x.esc(b.not_now)}</small>` : `, <span>expected next: ${pc(b.expect)} points</span>`}</li>`).join("")}</ul></details>
  ${S.runs.length ? `<details><summary>Expected and got</summary><ul class="nv">${S.runs.map(r => `<li><b data-en>${x.esc(r.name)}</b>: <span>expected ${pc(r.expect)}, got ${pc(r.got)}</span></li>`).join("")}</ul></details>` : ""}`; };

// ---------- the case: one goal, every reader, what is answered and what is open (bridge/kh_case.py)
const casesOn = x => { const C = x.L.desk?.cases; if (!C?.length) return ""; const ST = { answered: "Answered", partly: "Partly", open: "Open" };
  return `<h4>${IT} The goal, and how near it is</h4><p>A position that every reader can decide with. What is open becomes the next run, without being asked.</p>${C.map(c => `<details><summary><b data-en>${x.esc(c.name)}</b>: <b>${Math.round(100 * c.share)}%</b> <span>of what the readers ask is answered</span></summary><p><span>Runs so far: ${c.runs}</span></p>
  ${c.doubts.length ? `<p><b>Numbers in doubt</b></p><ul class="nv" data-en>${c.doubts.map(d => `<li>${x.esc(d)}</li>`).join("")}</ul>` : ""}
  ${c.roles.map(r => `<details><summary${c.own ? " data-en" : ""}><b>${x.esc(r.name)}</b>: <span>${x.esc(r.decides)}</span></summary><ul class="nv">${r.answers.map(a => `<li><b>${ST[a.state]}</b> <span${c.own ? " data-en" : ""}>${x.esc(a.ask)}</span>${a.lines.length ? `<ul data-en>${a.lines.slice(0, 4).map(l => `<li>${x.esc(l)}</li>`).join("")}</ul>` : ""}</li>`).join("")}</ul></details>`).join("")}</details>`).join("")}`; };

// ---------- how far each program was followed from paper to contract to account (bridge/kh_follow.py)
const chainsOn = x => { const C = x.L.desk?.chains; if (!C) return ""; const m = v => "$" + (v / 1e9).toFixed(1) + "B";
  return `<h4>${IT} Followed from paper to contract to account</h4><p>No file gives the money of one weapon. So it goes from key to key, round after round, and starts again where it stopped.</p>
  ${C.programs.length ? C.programs.map(p => `<details><summary><b data-en>${x.esc(p.name)}</b>: <span>${p.contracts} contracts, ${p.passes} passes</span></summary><ul class="nv"><li><b>${m(p.usd)}</b> <span>followed</span></li><li><b>${p.usd ? Math.round(100 * p.one / p.usd) : 0}%</b> <span>of it to one account</span></li><li><b>${p.open}</b> <span>contracts fit and are not proven, so they are not counted</span></li></ul>${p.finds.length ? `<ul class="nv" data-en>${p.finds.map(f => `<li>${x.esc(f)}</li>`).join("")}</ul>` : ""}</details>`).join("") : "<p>The first round has not finished yet.</p>"}
  ${C.lines?.length ? `<h4>${IT} Line of accounting, used as a filter</h4><p>SAR and budget books say in which account, activity and line the money of a program stands. The same elements stand in the money files. Contracts on record judge each filter.</p>${C.lines.map(p => `<details><summary><b data-en>${x.esc(p.name)}</b>: <span>${p.filters.length} filters that cut</span></summary><p data-en>${x.esc(p.text)}</p><ul class="nv" data-en>${[...p.filters, ...p.finds].map(f => `<li>${x.esc(f)}</li>`).join("")}</ul></details>`).join("")}` : ""}
  ${C.ways.length ? `<details><summary>Ways it found and tested by itself</summary><ul class="nv">${C.ways.map(w => `<li><b data-en>${x.esc(w.way)}</b>: <span>right ${w.right} of ${w.right + w.wrong} times</span></li>`).join("")}</ul></details>` : ""}`; };

// ---------- risks: what could go wrong and has not yet (bridge/kh_risk.py). Each has a check, a plan and a day
const RS = { real: "True, the plan runs", ticket: "The coach has it", owner: "Needs you", open: "Being checked", cleared: "Checked and fine" };
const RM = { hold: "Stop using it until it proves itself", heal: "Repair itself, then prove it", fetch: "Download it again", absorb: "Turn the downloads into tables", trace: "Follow the next program", copy: "Make a copy", second: "Look for a second source", ticket: "Ticket for the coach", owner: "Ask you", watch: "Look again tomorrow" };
function deskRisks(x) {
  const R = x.L.desk?.risks, mv = m => `<span>${RM[m] || m}</span>`;
  if (!R) return `<div class="calm"><h3>The risk watch is not installed yet.</h3><p class="say1">It comes with the next bridge.</p></div>`;
  return `<div class="dkl"><section><h4>${IT} No risk without a plan</h4><p>A risk enters only with a check, a plan and a day. Plain code runs the check, makes the next move, and checks again.</p>
  <ul class="nv">${Object.keys(RS).map(k => `<li><b>${R.n[k] || 0}</b> <span>${RS[k]}</span></li>`).join("")}<li><b>${R.bare}</b> <span>Without a plan</span></li></ul>
  <h4>Where they come from</h4><p>Missions that admit a gap. A second look that supposes the result is wrong. Any agent of the fleet. The gaps the build left open.</p>
  <h4>What it learned</h4>${Object.keys(R.helps).length ? `<ul class="nv">${Object.entries(R.helps).flatMap(([c, h]) => Object.entries(h).map(([m, [y, n]]) => `<li><b data-en>${x.esc(c)}</b> ${mv(m)}: <span>helped ${y} of ${y + n} times</span></li>`)).join("")}</ul>` : "<p>Nothing yet. A move that clears a risk is tried first next time.</p>"}</section>
  <section><h4>${IT} The risks</h4>${R.risks.map(r => `<details ${r.state === "real" || r.state === "owner" ? "open" : ""}><summary><b>${RS[r.state] || r.state}</b>: <span>${x.esc(r.what)}</span></summary>${r.why ? `<p data-en>${x.esc(r.why)}</p>` : ""}
    <p><b>Plan</b>: ${r.plan.map(mv).join(", ")}</p>${r.proof ? `<p><b>What the check saw</b>: <span data-en>${x.esc(r.proof)}</span></p>` : "<p>The first check has not run yet.</p>"}${r.held ? "<p><b>This source is on hold.</b></p>" : ""}
    ${r.tries.length ? `<ol>${r.tries.map(t => `<li><b>${mv(t.move)}</b>${t.result ? `: <span>${t.result === "helped" ? "helped" : t.result === "did not help" ? "did not help" : "could not be done"}</span>` : ""}</li>`).join("")}</ol>` : ""}</details>`).join("")}</section></div>`;
}

// ---------- the page
function deskPage(x) {
  const D = x.L.desk, e = D?.engine, its = deskItems(x).filter(o => !isLater(o)), n = its.length, stop = its.filter(o => o.grp === "stop").length, tab = DT.some(t => t[0] === Y.tab) ? Y.tab : n ? "now" : "ask", at = loopAt(e), V = { ask: deskAsk, now: deskNow, goal: deskGoal, proof: deskProof, limits: deskLimits, watch: deskWatch, knows: deskKnows, risks: deskRisks };
  const cnt = { now: stop || "", goal: D?.goals?.tree ? `${D.goals.tree.claims.filter(c => c.stands === 1).length}/${D.goals.tree.claims.length}` : D?.goals?.list?.length ? `${D.goals.list.filter(g => g.met).length}/${D.goals.list.length}` : "", proof: D?.key ? `${D.key.n}/${D.key.need}` : "" }, tl = ([id, a, b]) => `<button role="tab" class="hu ${id === "now" && stop ? "hot" : ""}" data-dtab="${id}" aria-selected="${tab === id}">${ME}<b>${a}</b>${cnt[id] ? `<i class="ct">${cnt[id]}</i>` : ""}<small>${id === "now" && n ? `${n} card${n > 1 ? "s" : ""}, one at a time` : b}</small></button>`;
  return `<div class="onev desk"><div class="dkr" role="tablist" aria-label="Your part and its part">${tl(DT[2])}${tl(DT[0])}<div class="mach" aria-label="What it does by itself"><p>${IT}<b>It does the rest by itself</b><span>${!x.L.on ? "no reading yet" : e?.stopped ? "stopped by you" : e?.running ? x.esc(e.now || "working") : D ? "resting" : ""}</span></p><ol>${LOOP9.map((t, i) => `<li class="${i === at ? "on" : ""}">${t}</li>`).join("")}</ol></div>${tl(DT[1])}${tl(DT[3])}${tl(DT[4])}${tl(DT[5])}${tl(DT[6])}${tl(DT[7])}</div>
  <section class="dks" role="tabpanel">${V[tab](x)}</section></div>`;
}

// ---------- what the buttons do
Truth.pages.desk = deskPage;
{
  const owns0 = Truth.owns, click0 = Truth.click, submit0 = Truth.submit, enter0 = Truth.enter, KEYS = ["dtab", "dk", "did", "pick", "fid2", "put", "right", "where", "kind", "edit", "dg", "slot", "mode", "eng", "auto", "rl", "rd", "rule1"], mine = b => !!b?.closest(".desk") && KEYS.some(k => k in b.dataset);
  const say = (t, x) => { Y.msg = t; const e = document.getElementById("dkM"); if (e) { e.hidden = !t; e.textContent = t; } else x.redraw(); };
  // Send one answer. The card goes away only when the Mac has taken it.
  const send = async (x, kind, body, label, after) => { if (Y.busy) return; Y.busy = true; say("Sending it to the Mac…", x); try { const v = await x.S.push(kind, body, label); Y.msg = ""; after?.(v); } catch (e) { Y.msg = e.message; } finally { Y.busy = false; keepY(); x.redraw(); } };
  const load = async (id, x) => { if (Y.png[id]?.png || !id) return; try { Y.png[id] = (await x.S.push("ref", { op: "key", slot: id }, "Open a page")).ref; } catch (e) { Y.png[id] = { error: e.message }; } if (Y.slot === id) x.redraw(); };
  const own = (x, body, label, done) => send(x, "owner", body, label, v => { Y.msg = done || (v.status ? `${v.status[0].toUpperCase()}${v.status.slice(1)}.` : ""); Y.edit = ""; });
  const gone = (o, t) => v => { Y.done[o.id] = 1; delete Y.picks[o.id]; Y.fid = Y.edit = ""; Y.msg = t; };
  const noteOf = o => { const P = Y.picks[o.id] || {}, s = o.w?.spec, l = []; if (s) for (const [k, v] of Object.entries(P)) if (v === false) l.push(k[0] === "a" ? `This assumption is not so: ${s.assumes[+k.slice(1)]}` : `This check is wrong: ${s.checks[+k.slice(1)]}`); const n = document.getElementById("dkN")?.value.trim(); if (n) l.push(n); return l.join("\n").slice(0, 2000); };
  const DO = {
    yes(o, x) {
      const n = noteOf(o); if (o.kind === "gate") return send(x, "signal", { flow: o.id, signal: "approve", note: n }, `Yes: ${o.t}`, gone(o, "Your yes is on the Mac. The mission goes on."));
      if (o.kind === "run") return send(x, "job", { action: "harness.approve", params: { run: o.id } }, `Yes: ${o.t}`, gone(o, "It is being built. The Tracker shows it."));
      if (o.kind === "change") return own(x, { op: "change", id: o.id, do: "approve" }, `Yes: change ${o.id}`);
      if (o.kind === "fact") return send(x, "fact", { id: o.f.id, yes: true, note: n }, "Gold fact", gone(o, "It is gold now."));
      if (o.kind === "mark") return send(x, "rate", { flow: o.id, good: true, note: n, marks: o.w.right.map((_, i) => Y.picks[o.id]?.[i] ?? null) }, `Right: ${o.t}`, gone(o, "Marked right."));
    },
    no(o, x) {
      const n = noteOf(o), P = Y.picks[o.id] || {}, miss = o.kind === "mark" ? o.w.right.filter((_, i) => P[i] === false) : [], all = [...miss.map(t => `Not met: ${t}`), n].filter(Boolean).join(". ").slice(0, 600);
      if (o.kind !== "fact" && all.length < 5) { say("Say what should be different, in a few words.", x); document.getElementById("dkN")?.focus(); return; }
      if (o.kind === "gate") return send(x, "signal", { flow: o.id, signal: "send_back", note: n }, `Sent back: ${o.t}`, gone(o, "Sent back with your note."));
      if (o.kind === "run") return send(x, "owner", { op: "run.again", run: o.id, note: n }, `Again: ${o.t}`, gone(o, "It starts again with your changes."));
      if (o.kind === "change") return own(x, { op: "change", id: o.id, do: "refuse", why: n }, `No: change ${o.id}`);
      if (o.kind === "fact") return send(x, "fact", { id: o.f.id, yes: false, note: n }, "Not a gold fact", gone(o, "It stays out."));
      if (o.kind === "mark") return send(x, "rate", { flow: o.id, good: false, note: all, marks: o.w.right.map((_, i) => P[i] ?? null) }, `Wrong: ${o.t}`, gone(o, "Marked wrong. It learns from your reason."));
    },
    answers(o, x) { const a = [...document.querySelectorAll("[data-qa]")].map(e => e.value.trim()); if (a.some(t => t.length < 3)) return say("Answer each one, or press I do not know under it.", x); send(x, "signal", { flow: o.id, signal: "approve", note: o.w.asks.map((q, i) => `Question: ${q}\nAnswer: ${a[i]}`).join("\n\n").slice(0, 2000) }, `Answered: ${o.t}`, gone(o, "Your answers are on the Mac.")); },
    clear(o, x) { const P = Y.picks[o.id] ||= {}; for (const i of o.w.items) if (i.ok && !(i.id in P)) P[i.id] = true; Y.fid = ""; keepY(); x.redraw(); },
    send(o, x) { const P = Y.picks[o.id] || {}, n = Object.values(P).filter(v => v === true).length; send(x, "signal", { flow: o.id, signal: "approve", note: "", picks: Object.fromEntries(Object.entries(P).filter(([, v]) => v !== null)) }, `Judged: ${o.t}`, gone(o, `${n} accepted. The mission goes on.`)); },
    again(o, x) { Y.edit = Y.edit === "again" ? "" : "again"; x.redraw(); document.getElementById("dkN")?.focus(); },
    resume(o, x) { send(x, "signal", { flow: o.id, signal: "resume" }, `Go on: ${o.t}`, gone(o, "It goes on.")); }, stop(o, x) { send(x, "signal", { flow: o.id, signal: "stop" }, `End: ${o.t}`, gone(o, "Ended.")); },
    later(o, x) { Y.later[o.id] = Date.now() + DAY1; for (const k in Y.later) if (Y.later[k] < Date.now()) delete Y.later[k]; Y.msg = Y.fid = ""; keepY(); x.redraw(); },
    wake(o, x) { Y.later = {}; keepY(); x.redraw(); },
    noedit(o, x) { Y.edit = ""; x.redraw(); }, purpose(o, x) { own(x, { op: "purpose", text: document.getElementById("dkG").value }, "The goal", "Kept. It works toward this from its next step."); }, direction(o, x) { const e = document.getElementById("dkD"); e.defaultValue = e.value; own(x, { op: "direction", text: e.value }, "What comes first", "It reads this before it writes its next change."); },
    another(o, x) { const l = x.L.desk.key.slots.filter(a => a.by !== "owner" && a.id !== Y.slot), s = l[Math.floor(Math.random() * l.length)] || x.L.desk.key.slots[0]; Y.slot = s.id; Y.typed = Y.twice = Y.msg = ""; x.redraw(); load(s.id, x); },
    start(o, x) { ask(x, false); }, queue(o, x) { ask(x, true); },
  };
  async function ask(x, wait) {
    const a = Y.ask, { brief } = askWords(), sol = a.kind === "solve" ? document.getElementById("akS")?.value : "", what = { mission: a.kind, rounds: 2, params: { ask: a.text.trim(), ...(sol ? { solution: sol } : {}), ...(Object.keys(brief).length ? { brief } : {}) } }, name = `${ASKK[a.kind][0]}: ${(a.text.trim() || x.SOL.find(s => s.id === sol)?.name || "").slice(0, 80)}`, clean = () => { Y.ask = { ...Y.ask, text: "", right: [""], example: "", where: "", never: "" }; };
    if (wait) { x.S.add("flow", what, name); clean(); Y.msg = `On the waiting list. It goes out at ${x.nextAt()}, or when you press Sync now.`; keepY(); return x.redraw(); }
    await send(x, "flow", what, name, v => { clean(); Y.msg = "Started on the Mac. It comes back here when it needs you. Follow it on the Tracker."; x.S.follow(true); });
  }
  Truth.owns = b => mine(b) || owns0(b);
  Truth.click = async (e, x) => {
    const b = e.target.closest("button"); if (!mine(b)) return click0(e, x); const d = b.dataset, o = deskItems(x).find(i => i.id === Y.id);
    if (d.dtab) { Y.tab = d.dtab; Y.msg = Y.edit = ""; keepY(); x.redraw(); x.top(); document.querySelector(`.desk [data-dtab="${d.dtab}"]`)?.focus({ preventScroll: true }); return true; }
    if (d.dk) { DO[d.dk]?.(o, x); return true; }
    if (d.did) { Y.id = d.did; Y.fid = Y.msg = Y.edit = ""; keepY(); x.redraw(); return true; }
    if ("pick" in d) { const P = Y.picks[o.id] ||= {}, v = d.v === "1" ? true : d.v === "0" ? false : null, note = document.getElementById("dkN")?.value; if (P[d.pick] === v && !o.w.items) delete P[d.pick]; else P[d.pick] = v; if (o.w.items) { const I = o.w.items, k = I.findIndex(i => i.id === d.pick); Y.fid = (I.slice(k + 1).find(i => !(i.id in P)) || I.find(i => !(i.id in P)) || I[k]).id; } keepY(); const y = document.querySelector(".dkbd")?.scrollTop; x.redraw(); const s = document.querySelector(".dkbd"); if (s && !o.w.items) s.scrollTop = y; const t = document.getElementById("dkN"); if (t && note) t.value = note; return true; }
    if (d.fid2) { Y.fid = d.fid2; x.redraw(); return true; }
    if (d.put) { const t = b.closest(".qa").querySelector("textarea"); t.value = d.put; t.focus(); return true; }
    if (d.kind) { Y.ask.kind = d.kind; Y.msg = ""; keepY(); x.redraw(); return true; }
    if (d.right) { const r = Y.ask.right, i = r.findIndex(t => !t.trim()); if (i < 0) { if (r.length < 6) r.push(d.right); } else r[i] = d.right; keepY(); x.redraw(); return true; }
    if (d.where) { Y.ask.where = d.where; keepY(); x.redraw(); return true; }
    if (d.edit) { Y.edit = d.edit; x.redraw(); document.getElementById("dkG")?.focus(); return true; }
    if (d.dg) { Y.g = b.getAttribute("aria-expanded") === "true" ? "-" : d.dg; const s = document.querySelector(".bn"), y = s?.scrollTop; x.redraw(); const n = document.querySelector(".bn"); if (n) n.scrollTop = y; return true; }
    if (d.slot) { Y.slot = Y.slot === d.slot ? "" : d.slot; Y.typed = Y.twice = Y.msg = ""; x.redraw(); load(Y.slot, x); return true; }
    if ("watch" in d) { own(x, { op: "watch", on: b.getAttribute("aria-checked") !== "true" }, "Handle trouble by itself"); return true; }
    if (d.mode) { own(x, { op: "mode", tier: d.mode, to: b.getAttribute("aria-checked") === "true" ? "ask" : "auto" }, "What it may do alone"); return true; }
    if ("eng" in d) { own(x, { op: "engine", to: b.getAttribute("aria-checked") === "true" ? "stop" : "go" }, "Improve itself", b.getAttribute("aria-checked") === "true" ? "Stopped. A run that is going ends within seconds and is not lost." : "Allowed again."); return true; }
    if ("auto" in d) { send(x, "autopilot", { on: b.getAttribute("aria-checked") !== "true", hour: x.L.lab?.autopilot?.hour ?? 21 }, "Evening run"); return true; }
    if (d.rl) { own(x, { op: "rule.set", id: d.rl, on: b.getAttribute("aria-checked") !== "true" }, "A standing rule"); return true; }
    if (d.rd) { own(x, { op: "rule.drop", id: d.rd }, "Remove a rule"); return true; }
    if (d.rule1) { own(x, { op: "rule.add", text: d.rule1, for: "all" }, "A standing rule"); return true; }
    return false;
  };
  Truth.submit = async (f, by, x) => {
    if (f.dataset.form === "rule") { const v = new FormData(f); own(x, { op: "rule.add", text: v.get("text"), for: v.get("for") }, "A standing rule"); return true; }
    if (f.dataset.form === "key") { const t = f.typed.value.trim(), id = Y.slot; Y.typed = t; send(x, "owner", { op: "key", slot: id, typed: t, sure: Y.twice === id }, "A value read from the page", v => { if (v.state === "differs") { Y.twice = id; Y.msg = "The code read something else. Look once more. If you are sure, press I am sure, and your reading counts."; return; } Y.twice = Y.typed = ""; Y.msg = v.state === "kept" ? "Two readers agree." : "Kept as you read it. The difference is on record."; const s = x.L.desk.key.slots.find(a => a.id === id); if (s) Object.assign(s, { by: "owner", agrees: v.state === "kept" }); }); return true; }
    return submit0(f, by, x);
  };
  Truth.enter = (p, x) => { if (p === "desk") { Y.msg = ""; Y.done = {}; } enter0(p, x); };
  document.addEventListener("input", e => {
    const t = e.target, k = t.dataset?.ak; if (k) { if (k === "right") Y.ask.right[+t.dataset.i] = t.value; else Y.ask[k] = t.value; t.defaultValue = t.value; keepY(); const p = document.getElementById("akP"); if (p && globalThis.khX) { Y.msg = ""; p.innerHTML = msgY(khX()) + askGauge(khX()); } } if (t.name === "typed" && t.closest(".desk")) { Y.typed = t.value; t.defaultValue = t.value; if (Y.twice) { Y.twice = ""; } }
  });
  document.addEventListener("change", e => { if (e.target.id === "akS") { Y.ask.sol = e.target.value; keepY(); } });
  // Keys 1, 2 and 3 judge the fact on screen.
  document.addEventListener("keydown", e => { if (!/^[123]$/.test(e.key) || e.metaKey || e.ctrlKey || e.altKey || e.target.closest?.("input,textarea,select")) return; const b = document.querySelectorAll(".desk .three button")[+e.key - 1]; if (b) { e.preventDefault(); b.click(); } });
}
