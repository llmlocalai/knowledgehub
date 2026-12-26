// Runs on Vercel before the build. Gives every file of the building a version in its address, so a browser keeps it until it changes
// and does not ask the site again on every visit. In a normal checkout it does nothing.
import { createHash } from "node:crypto";
import { readdirSync, readFileSync, writeFileSync } from "node:fs";

const dir = "public/foundry-app/", page = `${dir}index.html`;
if (process.env.VERCEL || process.argv.includes("--force")) {
  const js = readdirSync(dir).filter(f => /\.(js|css)$/.test(f)), h = createHash("sha256");
  for (const f of js) h.update(readFileSync(dir + f));
  const v = h.digest("hex").slice(0, 10);
  let html = readFileSync(page, "utf8");
  html = html.replace(/((?:src|href)="(?:\.\/)?[\w-]+\.(?:js|css))"/g, `$1?v=${v}"`);
  // Modules call each other by plain names. The import map sends those names to the same version.
  const map = Object.fromEntries(["scene.js", "models.js", "film.js"].map(f => [`./${f}`, `./${f}?v=${v}`]));
  html = html.replace('{"imports":{', `{"imports":{${JSON.stringify(map).slice(1, -1)},`);
  if (!html.includes(`app.js?v=${v}`) || !html.includes(`"./scene.js?v=${v}"`)) throw new Error("stamp: the page was not stamped");
  writeFileSync(page, html);
  console.log(`stamp: ${js.length} files at version ${v}`);
}
