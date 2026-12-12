import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const tokensPath = path.resolve(__dirname, "..", "src", "styles", "tokens.css");

const REQUIRED_PAIRS = [
  ["ink", "bg"],
  ["ink", "surface"],
  ["ink-2", "surface"],
  ["ink-3", "surface"],
  ["on-accent", "accent"],
  ["red-ink", "red-soft"],
  ["yellow-ink", "yellow-soft"],
  ["green-ink", "green-soft"],
  ["accent-ink", "accent-soft"],
  ["on-brand", "brand-1"],
  ["on-brand", "brand-2"],
];

const MIN_RATIO = 4.5;

function extractBlock(css, selectorRegex) {
  const match = css.match(selectorRegex);
  if (!match) return null;
  const vars = {};
  const body = match[1];
  const varRegex = /--([a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{3,8})\s*;/g;
  let m;
  while ((m = varRegex.exec(body)) !== null) {
    vars[m[1]] = m[2];
  }
  return vars;
}

function hexToRgb(hex) {
  let h = hex.replace("#", "").trim();
  if (h.length === 3) {
    h = h
      .split("")
      .map((c) => c + c)
      .join("");
  }
  if (h.length !== 6) {
    throw new Error(`Unsupported hex color: ${hex}`);
  }
  return [
    parseInt(h.slice(0, 2), 16),
    parseInt(h.slice(2, 4), 16),
    parseInt(h.slice(4, 6), 16),
  ];
}

function relativeLuminance([r, g, b]) {
  const toLinear = (v) => {
    const s = v / 255;
    return s <= 0.04045 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * toLinear(r) + 0.7152 * toLinear(g) + 0.0722 * toLinear(b);
}

function contrastRatio(hexA, hexB) {
  const l1 = relativeLuminance(hexToRgb(hexA));
  const l2 = relativeLuminance(hexToRgb(hexB));
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

if (!fs.existsSync(tokensPath)) {
  console.error(`Missing tokens file: ${tokensPath}`);
  process.exit(1);
}

const css = fs.readFileSync(tokensPath, "utf8");
const lightVars = extractBlock(css, /:root\s*\{([\s\S]*?)\}/);
const darkVars = extractBlock(css, /\[data-theme="dark"\]\s*\{([\s\S]*?)\}/);

if (!lightVars || !darkVars) {
  console.error("Could not parse :root or [data-theme=\"dark\"] blocks in src/styles/tokens.css");
  process.exit(1);
}

let failed = false;

for (const [mode, vars] of [
  ["Light (:root)", lightVars],
  ["Dark ([data-theme=\"dark\"])", darkVars],
]) {
  console.log(`\n${mode}:`);
  for (const [fg, bg] of REQUIRED_PAIRS) {
    const fgHex = vars[fg];
    const bgHex = vars[bg];
    if (!fgHex || !bgHex) {
      console.error(`  FAIL  --${fg} / --${bg}: missing token (${fgHex ?? "undefined"} / ${bgHex ?? "undefined"})`);
      failed = true;
      continue;
    }
    const ratio = contrastRatio(fgHex, bgHex);
    const ok = ratio >= MIN_RATIO;
    const status = ok ? "PASS" : "FAIL";
    const line = `  ${status}  --${fg} (${fgHex}) / --${bg} (${bgHex}) = ${ratio.toFixed(2)}:1`;
    if (ok) {
      console.log(line);
    } else {
      console.error(line);
      failed = true;
    }
  }
}

if (failed) {
  console.error(`\ncheck:contrast failed (WCAG 2.1 AA requires >= ${MIN_RATIO}:1).`);
  process.exit(1);
}

console.log(`\ncheck:contrast passed (all ${REQUIRED_PAIRS.length * 2} pairs >= ${MIN_RATIO}:1).`);
