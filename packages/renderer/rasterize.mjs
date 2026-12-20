// Batch SVG -> PNG rasterizer used by the SVG Studio render pipeline.
// Usage: node rasterize.mjs manifest.json
// Manifest: { "check": true }  -> prints version info
//           { "frames": [ { "input": "a.svg", "output": "a.png" } ] }
import fs from "node:fs";
import path from "node:path";

let Resvg;
try {
  ({ Resvg } = await import("@resvg/resvg-js"));
} catch (err) {
  console.log(JSON.stringify({ ok: false, error: "Missing dependency @resvg/resvg-js. Run npm install in packages/renderer." }));
  process.exit(2);
}

const manifestPath = process.argv[2];
if (!manifestPath) {
  console.log(JSON.stringify({ ok: false, error: "No manifest path given" }));
  process.exit(2);
}
const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8"));

if (manifest.check) {
  console.log(JSON.stringify({ ok: true, resvg: "@resvg/resvg-js", node: process.version }));
  process.exit(0);
}

const errors = [];
let rendered = 0;
for (const frame of manifest.frames || []) {
  try {
    const svg = fs.readFileSync(frame.input, "utf8");
    const resvg = new Resvg(svg, {
      fitTo: { mode: "original" },
      font: { loadSystemFonts: true, defaultFontFamily: "Segoe UI" },
    });
    const png = resvg.render().asPng();
    fs.mkdirSync(path.dirname(frame.output), { recursive: true });
    fs.writeFileSync(frame.output, png);
    rendered += 1;
  } catch (err) {
    errors.push({ input: frame.input, error: String(err && err.message ? err.message : err) });
    if (errors.length > 5) break;
  }
}
console.log(JSON.stringify({ ok: errors.length === 0, rendered, errors }));
process.exit(errors.length === 0 ? 0 : 1);
