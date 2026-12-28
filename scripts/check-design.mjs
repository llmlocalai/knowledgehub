// Keeps the site on one design. Colors, fonts and text sizes live in public/foundry-app/theme.css and nowhere else.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

const files = [];
const walk = d => { for (const f of readdirSync(d, { withFileTypes: true })) f.isDirectory() ? walk(join(d, f.name)) : files.push(join(d, f.name)); };
walk("app"); walk("components"); files.push("public/foundry-app/index.html", "public/foundry-app/brain.html", "public/foundry-app/brain.js", "public/foundry-app/pages.js", "public/foundry-app/guide.js", "public/foundry-app/steps.js", "public/foundry-app/play.js", "public/foundry-app/truth.js", "public/foundry-app/build.js", "public/foundry-app/desk.js", "public/foundry-app/toons.js", "public/foundry-app/film.js");

const RULES = [
  [/text-\[[\d.]+(px|rem)\]|font-size:\s*[\d.]+(px|rem)|font:[^;"'`]*?\s[\d.]+px[ /]/g, "text size outside the eight in theme.css"],
  [/fonts\.googleapis|@fontsource|font-family:\s*["'][A-Z]/g, "font outside theme.css"],
  [/rounded-(sm|md|lg|xl|\[)|backdrop-blur|bg-gradient/g, "rounded, glass or gradient style"],
  [/\bDemo mode\b|\(demo\)/g, 'old wording, use "Rehearsal"'],
];
const HEX = [/#[0-9a-fA-F]{6}\b/g, "color outside theme.css"];
let bad = 0;
for (const f of files) {
  if (!/\.(tsx?|css|html|js)$/.test(f) || f.startsWith("components/ui/")) continue;
  const text = readFileSync(f, "utf8");
  const free = /layout\.tsx|manifest\.ts|login\/route\.ts|index\.html|pages\.js|(guide|steps|toons|film|play|truth|build|desk)\.js/.test(f); // browser chrome, drawings and the building's own art
  for (const [re, why] of free ? RULES : [...RULES, HEX]) for (const m of text.matchAll(re)) {
    bad++;
    console.log(`${f}:${text.slice(0, m.index).split("\n").length}  ${m[0].slice(0, 50)}  ${why}`);
  }
}
console.log(bad ? `${bad} places leave the shared design.` : `One design: ${files.length} files checked.`);
process.exit(bad ? 1 : 0);
