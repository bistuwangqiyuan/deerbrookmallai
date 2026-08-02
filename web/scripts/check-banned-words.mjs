#!/usr/bin/env node
import { readdir, readFile } from "node:fs/promises";
import path from "node:path";

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
// Windows path quirk with file URLs
const webRoot = process.cwd();

const BANNED = [
  "investment advice",
  "buy this stock",
  "sell this stock",
  "foot traffic sensors",
  "official partner of brookfield",
  "official partner of ggp",
  "guaranteed sales lift",
  "we measure real foot traffic",
  "placer equivalent",
];

const SKIP = new Set(["node_modules", ".next", "package-lock.json"]);

async function walk(dir, out = []) {
  const entries = await readdir(dir, { withFileTypes: true });
  for (const e of entries) {
    if (SKIP.has(e.name)) continue;
    const p = path.join(dir, e.name);
    if (e.isDirectory()) await walk(p, out);
    else if (/\.(tsx?|jsx?|md|json|css)$/.test(e.name)) out.push(p);
  }
  return out;
}

const files = await walk(webRoot);
const hits = [];
for (const file of files) {
  if (file.includes(`${path.sep}scripts${path.sep}check-banned`)) continue;
  const text = await readFile(file, "utf8");
  const lower = text.toLowerCase();
  for (const phrase of BANNED) {
    if (lower.includes(phrase)) {
      // Allow the ban-list definitions themselves and legal pages that prohibit the phrase.
      if (
        file.endsWith("constants.ts") ||
        file.includes(`${path.sep}legal${path.sep}`) ||
        file.includes(`${path.sep}faq${path.sep}`) ||
        file.endsWith("check-banned-words.mjs") ||
        file.endsWith("README.md")
      ) {
        continue;
      }
      hits.push({ file, phrase });
    }
  }
}

if (hits.length) {
  console.error("Banned phrase scan failed:");
  for (const h of hits) console.error(`  ${h.phrase} -> ${h.file}`);
  process.exit(1);
}
console.log(`Banned phrase scan passed (${files.length} files).`);
