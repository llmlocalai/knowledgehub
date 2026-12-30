// English and Chinese for the whole site. Every page and the building load this one file.
//   1  Text is cut into sentences. One English sentence becomes one Chinese sentence.
//   2  Numbers, paths, file names, commands and model tags are taken out first and put back unchanged: "Read 12 of 40" is looked up as "Read {0} of {1}".
//   3  The Chinese comes from zh.json (ships with the site) and from what the Mac translated since (kept in this browser).
//   4  A sentence with no Chinese yet stays English and waits in a list. Sync sends the list, the local model translates it, the next sync brings it back.
(() => {
  // The version of this file. Every data file takes it along, so a browser asks for each of them once and keeps it until the site changes.
  let v = ""; try { v = new URL(document.currentScript.src).searchParams.get("v"); if (parent !== window && parent.KH_V != null) v = parent.KH_V.slice(3); } catch {}
  window.KH_V = v && v !== "0" ? `?v=${v}` : "";
  const LANG = "kh.lang", OWN = "kh.zh.v2", ASK = "kh.zhq.v2", MINE = "kh.zh.mine", get = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } }, put = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };
  let lang = "en"; try { lang = localStorage.getItem(LANG) === "zh" ? "zh" : "en"; } catch {}
  const root = document.documentElement, zh = lang === "zh"; if (zh) root.lang = "zh-CN";
  const KEEP = new RegExp([
    /@D\d+@/, /\b[01]\d-[A-Z][A-Za-z]{4,}[\w-]*(?:\/[\w.-]+)*/, /(?:^|(?<=\s))_[a-z][a-z-]+\b(?![\/\w.-])/, /\b\d{1,2}:\d{2}(?::\d{2})?(?:\s[AP]M\b)?/,     /https?:\/\/[^\s"'<>]+/, /[~/][\w.-]+\/[\w.\-/<>*+%]*/, /\b(?:apps|logs|data|evals|models|workspace|nightly|tools|bridge|prompts|backups|backends|references|knowledge-bank|harness|agent-server|knowledgehub-bridge|mlx-community|solutions|h)\/[\w.\-/<>*]*[\w>*]/, /\b_?\w[\w.-]*(?:\/[\w.<>*-]+)*\/[\w-]+\.\w{2,7}\b/, /\b_(?:raw|collector|archive)\b[\w.\-/<>*]*/,
    /\b[\w-]+\.(?:py|sh|jsonl?|md|sqlite|command|sql|pdf|zip|txt|log|csv|plist|env|xlsx?|docx|com|app|gov)\b/, /(?:^|(?<=\s))--?[a-z][\w-]*/, /<[\w ]+>/, /\b[A-Za-z]\w*(?:_\w+)+\b/, /\b[\w.-]+:\d[\w.-]*\b/, /\b[a-z]+\.[a-z]+(?:\.[a-z]+)*\b(?!\.?\s+[A-Z])/,
    /\$?\d(?:[\d,.:\-/]*\d)?(?:(?!st\b|nd\b|rd\b|th\b)[A-Za-z]{1,3}\b)?%?(?:\s[AP]M\b)?/,
  ].map(r => r.source).join("|"), "g");
  const WORDS = /[A-Za-z]{2,}/, HAN = /[\u3400-\u9fff]/, SHORT = /(?:\b(?:U\.S|U\.S\.C|Vol|vol|para|paras|Sec|No|Inc|Corp|vs|e\.g|i\.e|Fig|Pub|Gen|St|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec)|\b[A-Z])\.$/;
  const cut = s => { const out = []; let a = 0; for (const m of s.matchAll(/[.!?…]["')\]]?\s+(?=["'(\[]?[A-Z0-9])/g)) { const e = m.index + m[0].length; if (SHORT.test(s.slice(a, e).trim())) continue; out.push(s.slice(a, e)); a = e; } out.push(s.slice(a)); return out; };
  const mask = s => { const keep = []; return [s.replace(/\s+/g, " ").trim().replace(KEEP, m => { const end = /[.,:;]$/.exec(m)?.[0] || ""; keep.push(end ? m.slice(0, -1) : m); return `{${keep.length - 1}}${end}`; }), keep]; };
  // The sign-in page is open to everyone, so its few words live here and not in zh.json.
  const DOOR = { "Evolution": "自我进化", "Loops": "改进循环", "MACLLP command center": "MACLLP 指挥中心", "command center": "指挥中心", "Sign in": "登录", "Sign in to run missions on the Mac Studio.": "登录后才能在 Mac Studio 上运行任务。", "Password": "密码", "Show": "显示", "Hide": "隐藏", "Signing in…": "正在登录…", "Keep me signed in for {0} days": "让我保持登录 {0} 天", "That password is not right.": "密码不对。", "Try again.": "再试一次。", "Too many wrong tries.": "错误次数太多。", "Wait ten minutes, then try again.": "等十分钟，然后再试一次。", "You are signed out.": "你已退出登录。", "That form could not be read.": "无法读取那份表单。" };
  let base = {}, own = get(OWN, {}), ready = false; const ask = new Set(get(ASK, [])), seen = new Set(), asked = new Set();
  let later = 0; const want = k => { if (!ready || k.length > 700 || ask.has(k) || /^[\w{}.\-/:@ⓘ]*[-_./{\d][\w{}.\-/:]*\.?$/.test(k) || /\((?:agent-server|mlx)\)$/.test(k)) return; ask.add(k); seen.add(k); clearTimeout(later); later = setTimeout(() => { put(ASK, [...ask].slice(-1500)); dispatchEvent(new Event("kh:zh")); }, 400); };
  // In a new sentence a date is one piece, already in Chinese: "December 21" is a day and "July 2026" is a month, and no model has to guess which.
  const MON = "January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec".split("|"), MN = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 2, 3, 4, 6, 7, 8, 9, 9, 10, 11, 12], DATE = new RegExp(`\\b(${MON.join("|")})\\.? (?:(\\d{1,2})(?!\\d)(?:, (\\d{4}))?|(\\d{4}))\\b`, "g");
  const dated = s => { const d = [], [k, keep] = mask(s.replace(DATE, (_, m, day, y1, y2) => { const y = y1 || y2; d.push(`${y ? `${y} 年 ` : ""}${MN[MON.indexOf(m)]} 月${day ? ` ${day} 日` : ""}`); return `@D${d.length - 1}@`; })); return [k, keep.map(x => /^@D\d+@$/.test(x) ? d[+x.slice(2, -1)] : x)]; };
  const bare = k => k.replace(/\{\d+\}/g, ""), fill = (v, keep) => v.replace(/\{(\d+)\}/g, (_, i) => keep[+i] ?? ""), know = k => own[k] ?? base[k];
  // "Build the exams: Honesty exam" and "Sources, Raw store" are put together from their parts when every part is known.
  const part = s => { const [k, keep] = mask(s), v = know(k); return v !== undefined ? fill(v, keep) : !WORDS.test(bare(k)) ? s.trim() : null; };
  const JOIN = [[/: (?=\S)/, "："], [/ \| /, " | "], [/ (?=\()/, " "], [/, (?=[A-Z])/, "、"], [/; /, "；"], [/ → | -> /, " → "]];
  const parts = s => { for (const [r, by] of JOIN) { const l = by === "：" ? [s.slice(0, s.search(r)), s.slice(s.search(r) + 2)] : s.split(r); if (s.search(r) < 1 || l.length < 2) continue; const v = l.map(x => part(x) ?? part(x.replace(/^\((.*)\)$/, "$1")) ?? (by === "：" ? parts(x) : null)); if (v.every(x => x !== null)) return v.map((x, i) => /^\(/.test(l[i]) && !/^[(（]/.test(x) ? `(${x})` : x).join(by); } const m = /^(Open|Back to|after|fits|Collect|Yes:|No:) (.+)$/.exec(s); if (m) { const a = part(m[1]), b = part(m[2]); if (a !== null && b !== null) return a + (/^[A-Za-z]/.test(b) ? " " : "") + b; } return null; };
  const one = s => { const [k, keep] = mask(s); if (!WORDS.test(bare(k)) || HAN.test(k)) return null; const v = know(k); if (v !== undefined) return fill(v, keep); const j = parts(s.trim()); if (j !== null) return j; if (/(?:…|\.\.\.)\s*$/.test(s) && s.length > 40) return null; /* half a sentence stays English: half a rule in Chinese can say the opposite */ DATE.lastIndex = 0; if (DATE.test(s)) { const [k2, keep2] = dated(s), v2 = know(k2); if (v2 !== undefined) return fill(v2, keep2); want(k2); return null; } want(k); return null; };
  // Chinese needs no space between sentences. A sentence that stays English keeps its own.
  const t = s => { if (!zh || !s || !WORDS.test(s)) return s; const head = /^\s*/.exec(s)[0], tail = /\s*$/.exec(s)[0]; let hit = false, out = ""; for (const p of cut(s.slice(head.length, s.length - tail.length || undefined))) { const v = one(p); if (v === null) out += p; else { hit = true; out += v; } } return hit ? head + out + (/[。！？：，]$/.test(out) ? "" : tail) : s; };
  const SKIP = "script,style,pre,textarea,kbd,.console,[data-en],[contenteditable]", CMD = /^\s*(?:python3?|cd|git|ollama|brew|open|curl|mkdir|psql|venv|npm|npx|pip|sudo|launchctl|POST|GET|\$|>)\b|&&|[={}|]|\\d/;
  const prose = s => !CMD.test(s) && (mask(s)[0].replace(/\{\d+\}/g, "").match(/[A-Za-z]{2,}/g) || []).length > 1;
  const text = n => { const now = n.nodeValue; if (now === n.__zh) return; n.__en = now; const p = n.parentElement; if (!p || !WORDS.test(now)) return; const c = p.closest("code"); if (c && !prose(c.textContent)) return; const v = t(now); if (v !== now) { n.__zh = v; n.nodeValue = v; both(p, now); if (p.tagName === "OPTION" && !p.hasAttribute("value")) p.setAttribute("value", now.trim()); } };
  // Words of an official paper, or a quote from one: the exact English stays under the Chinese, because only the original can be cited.
  const both = (p, now) => { const b = p.closest("blockquote,.tx,[data-both]"); if (b) { if (b.firstChild === b.lastChild) b.dataset.orig = now.trim(); else p.title = now.trim(); } };
  const ATT = ["placeholder", "title", "aria-label", "alt"];
  const attrs = e => { for (const a of ATT) { const now = e.getAttribute?.(a); if (!now || e.__a?.[a] === now) continue; const v = t(now); if (v !== now) { (e.__a ??= {})[a] = v; e.setAttribute(a, v); } } };
  const walk = r => {
    if (r.nodeType === 3) { if (!r.parentElement?.closest(SKIP)) text(r); return; }
    if (r.nodeType !== 1 || r.closest(SKIP)) { if (r.matches?.("textarea,pre")) attrs(r); return; }
    attrs(r); const w = document.createTreeWalker(r, 5, { acceptNode: n => n.nodeType === 1 && n.matches(SKIP) ? (attrs(n), 2) : 1 });
    for (let n = w.nextNode(); n; n = w.nextNode()) n.nodeType === 3 ? text(n) : attrs(n);
  };
  const show = () => root.classList.remove("zh-wait");
  let on = false, tell; const done = new Promise(r => { tell = r; });
  async function start() {
    if (on) return; on = true; if (!zh) { tell(); return show(); }
    try { base = await (await fetch(`/foundry-app/zh.json${window.KH_V}`, window.KH_V ? {} : { cache: "no-cache" })).json(); } catch {}
    base = { ...DOOR, ...(base.signin ? {} : base) };
    { const m = new Set(get(MINE, [])); for (const k of Object.keys(own)) if (base[k] !== undefined && !m.has(k)) delete own[k]; put(OWN, own); }
    ready = true; for (const k of [...ask]) if ((own[k] ?? base[k]) !== undefined) ask.delete(k);
    tell(); walk(root); show(); dispatchEvent(new Event("kh:lang"));
    new MutationObserver(l => { for (const m of l) m.type === "childList" ? m.addedNodes.forEach(walk) : m.type === "characterData" ? walk(m.target) : attrs(m.target); }).observe(root, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATT });
    addEventListener("storage", e => { if (e.key === OWN) { own = get(OWN, {}); again(); } if (e.key === ASK) for (const k of get(ASK, [])) ask.add(k); });
  }
  // New Chinese has arrived: look at every text that is still English.
  function again() { for (const k of [...ask]) if (own[k] !== undefined) ask.delete(k); const w = document.createTreeWalker(root, 4); for (let n = w.nextNode(); n; n = w.nextNode()) if (n.__zh !== n.nodeValue || (n.__en && /[a-z]{3}/.test(n.nodeValue))) { if (n.__en && n.nodeValue === n.__zh) { n.nodeValue = n.__en; n.__zh = undefined; } walk(n); } document.querySelectorAll("[title],[placeholder],[aria-label]").forEach(attrs); dispatchEvent(new Event("kh:zh")); }
  window.KH_TR = {
    lang, zh, t, done, start, mask, cut, parts, feed(d) { base = d; ready = true; },
    set(l) { try { localStorage.setItem(LANG, l); } catch {} location.reload(); },
    waiting: () => { const all = new Set([...get(ASK, []), ...ask]); return [...all].filter(k => (own[k] ?? base[k]) === undefined); },
    learn(d, mine) { d = { ...d }; if (mine) put(MINE, Object.keys(d)); else for (const k of Object.keys(d)) if (base[k] !== undefined) { delete d[k]; ask.delete(k); } const n = Object.keys(d); if (!n.length) return; own = { ...get(OWN, {}), ...d }; for (const k of n) ask.delete(k); put(OWN, own); put(ASK, [...ask]); again(); },
    drop(keys) { for (const k of keys) ask.delete(k); put(ASK, [...ask]); dispatchEvent(new Event("kh:zh")); },
    size: () => ({ site: Object.keys(base).length, mac: Object.keys(own).length }),
  };
  if (zh) { root.classList.add("zh-wait"); setTimeout(show, 2500); }
})();
