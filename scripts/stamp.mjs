// Runs on Vercel before the build. Gives every file of the building a version in its address, so a browser keeps it until it changes
// and does not ask the site again on every visit. In a normal checkout it does nothing.
import { createHash } from "node:crypto";
import { readdirSync, readFileSync, writeFileSync } from "node:fs";

const dir = "public/foundry-app/";
if (process.env.VERCEL || process.argv.includes("--force")) {
  const js = readdirSync(dir).filter(f => /\.(js|css|json)$/.test(f)), h = createHash("sha256");
  for (const f of js) h.update(readFileSync(dir + f));
  const v = h.digest("hex").slice(0, 10);
  // Modules call each other by plain names. The import map sends those names to the same version.
  const map = Object.fromEntries(["scene.js", "models.js", "film.js"].map(f => [`./${f}`, `./${f}?v=${v}`]));
  for (const page of ["index.html", "brain.html"]) {
    let html = readFileSync(dir + page, "utf8");
    html = html.replace(/((?:src|href)="(?:\.\/)?[\w-]+\.(?:js|css))"/g, `$1?v=${v}"`).replace('{"imports":{', `{"imports":{${JSON.stringify(map).slice(1, -1)},`);
    if (!html.includes(`i18n.js?v=${v}`) || (page === "index.html" && !(html.includes(`app.js?v=${v}`) && html.includes(`"./scene.js?v=${v}"`)))) throw new Error(`stamp: ${page} was not stamped`);
    writeFileSync(dir + page, html);
  }
  console.log(`stamp: ${js.length} files at version ${v}`);
}
