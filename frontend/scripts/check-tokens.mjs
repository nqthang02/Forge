import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, "..");
const srcDir = path.join(rootDir, "src");

const ALLOWED_EXTS = new Set([".ts", ".tsx", ".css"]);

const PATTERNS = [
  { name: "raw-hex", regex: /#[0-9a-fA-F]{3,8}\b/g },
  { name: "raw-rgb", regex: /rgba?\(/g },
  { name: "arbitrary-text-px", regex: /text-\[\d+px\]/g },
  { name: "arbitrary-bg-hex", regex: /bg-\[#/g },
  { name: "arbitrary-shadow-rgba", regex: /shadow-\[[^\]]*rgba/g },
];

function walk(dir, files = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const fullPath = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      walk(fullPath, files);
    } else if (ALLOWED_EXTS.has(path.extname(entry.name))) {
      files.push(fullPath);
    }
  }
  return files;
}

function isExcluded(relPosix) {
  if (relPosix === "src/styles/tokens.css") return true;
  if (relPosix.startsWith("src/mocks/")) return true;
  // Mã vendored từ Lucian UX/UI Prompt (MIT): giữ nguyên giá trị gốc; màu đã nối sang token ở styles/lucian/tokens.css
  if (relPosix.startsWith("src/styles/lucian/")) return true;
  return false;
}

const files = walk(srcDir);
const violations = [];

for (const filePath of files) {
  const relPosix = path.relative(rootDir, filePath).split(path.sep).join("/");
  if (isExcluded(relPosix)) continue;

  const content = fs.readFileSync(filePath, "utf8");
  const lines = content.split(/\r?\n/);

  lines.forEach((line, idx) => {
    // Dòng giấy phép bắt buộc của Lucian UX/UI Prompt ("#072" là số hiệu thành phần, không phải mã màu)
    if (/Lucian UX\/UI Prompt #\d{3}/.test(line)) return;
    for (const { name, regex } of PATTERNS) {
      regex.lastIndex = 0;
      let match;
      while ((match = regex.exec(line)) !== null) {
        violations.push({
          file: relPosix,
          line: idx + 1,
          rule: name,
          match: match[0],
          text: line.trim(),
        });
      }
    }
  });
}

if (violations.length > 0) {
  console.error(`Found ${violations.length} token violation(s):`);
  for (const v of violations) {
    console.error(`  ${v.file}:${v.line} [${v.rule}] "${v.match}" -> ${v.text}`);
  }
  process.exit(1);
}

console.log(`check:tokens passed (${files.length} files scanned, 0 violations).`);
