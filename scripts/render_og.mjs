/**
 * Build-only 1200x630 PNG Social Preview Card renderer (@resvg/resvg-js + committed Inter OFL fonts).
 * Reads JSON payload from stdin, renders deterministic PNGs to public/mp/{id}/og.png,
 * and uses an input SHA-256 manifest to skip unchanged cards so rebuilds stay fast & byte-identical.
 */
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const { Resvg } = require("@resvg/resvg-js");
const tpl = require("../public/templates.js");

const ROOT_DIR = path.resolve(__dirname, "..");
const FONT_FILES = [
  path.join(ROOT_DIR, "data", "fonts", "inter-latin-400-normal.woff2"),
  path.join(ROOT_DIR, "data", "fonts", "inter-latin-700-normal.woff2"),
  path.join(ROOT_DIR, "data", "fonts", "inter-latin-ext-400-normal.woff2"),
  path.join(ROOT_DIR, "data", "fonts", "inter-latin-ext-700-normal.woff2"),
];

function truncate(text, maxLen) {
  const s = String(text || "").trim();
  if (s.length <= maxLen) return s;
  return s.slice(0, maxLen - 1).trimEnd() + "…";
}

function getPartyColor(partyName) {
  const p = String(partyName || "").toLowerCase();
  if (p.includes("labour")) return "#d40036";
  if (p.includes("conservative")) return "#006cb5";
  if (p.includes("liberal democrat")) return "#faa61a";
  if (p.includes("scottish national") || p === "snp") return "#e6c300";
  if (p.includes("green")) return "#007a3d";
  if (p.includes("reform")) return "#12b6cf";
  if (p.includes("plaid cymru")) return "#3f8428";
  if (p.includes("sinn f")) return "#326760";
  if (p.includes("democratic unionist") || p === "dup") return "#d46a4c";
  if (p.includes("restore")) return "#0b2a5b";
  if (p.includes("speaker")) return "#475569";
  return "#475569";
}

function buildOgSvg(card) {
  const nameRaw = String(card.name || "");
  const nameText = truncate(nameRaw, 38);
  const nameSize = nameText.length > 30 ? 40 : nameText.length > 23 ? 46 : 52;

  const constRaw = String(card.constituency || "");
  const constText = truncate(constRaw, 44);
  const partyText = truncate(card.party || "Independent", 34);
  const bandText = truncate(card.distance_band || "Distance band N/A", 32);
  const categoryText = truncate(card.comparison_category || "Not enough data to compare", 36);

  const discValueText = truncate(card.discretionary_display || "N/A", 24);
  const discSubText = truncate(card.discretionary_sub || "Discretionary (2025-26)", 34);
  const intValueText = truncate(card.interests_display || "£0.00", 24);
  const staffValueText = truncate(card.staffing_display || "N/A", 24);
  const footerMetaText = truncate(
    `mpcheck.uk/mp/${card.member_id}  ·  IPSA ${card.ipsa_period || "2023–27"}  ·  Open Parliament Licence v3.0`,
    90
  );

  const partyColor = getPartyColor(partyText);
  const esc = tpl.escapeHtml;

  return `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0b111b"/>
      <stop offset="100%" stop-color="#131c2b"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="630" fill="url(#bg)"/>
  <rect x="0" y="0" width="1200" height="8" fill="#60a5fa"/>

  <!-- Header Brand -->
  <rect x="64" y="48" width="44" height="44" rx="10" fill="#1e293b" stroke="#334155" stroke-width="2"/>
  <text x="86" y="77" text-anchor="middle" font-family="Inter" font-size="18" font-weight="700" fill="#ffffff">MP</text>
  <circle cx="102" cy="54" r="6" fill="#10b981"/>
  <text x="126" y="69" font-family="Inter" font-size="22" font-weight="700" fill="#f8fafc">MPCheckUK</text>
  <text x="126" y="92" font-family="Inter" font-size="15" font-weight="400" fill="#94a3b8">Official UK Parliament &amp; IPSA Spending in Context</text>

  <!-- Main Identity Card -->
  <rect x="64" y="122" width="1072" height="428" rx="16" fill="#162133" stroke="#2a3950" stroke-width="2"/>
  <rect x="64" y="122" width="10" height="428" rx="4" fill="${esc(partyColor)}"/>

  <text x="104" y="192" font-family="Inter" font-size="${nameSize}" font-weight="700" fill="#f8fafc">${esc(nameText)}</text>
  <text x="104" y="234" font-family="Inter" font-size="25" font-weight="400" fill="#cbd5e1">${esc(constText)}  ·  #${esc(String(card.member_id))}</text>

  <!-- Party / Band / Peer Category Chips -->
  <rect x="104" y="262" width="320" height="40" rx="20" fill="${esc(partyColor)}"/>
  <text x="264" y="288" text-anchor="middle" font-family="Inter" font-size="18" font-weight="700" fill="#ffffff">${esc(partyText)}</text>

  <rect x="440" y="262" width="260" height="40" rx="20" fill="#1e2c42" stroke="#3b4f6e" stroke-width="1.5"/>
  <text x="570" y="288" text-anchor="middle" font-family="Inter" font-size="17" font-weight="700" fill="#e2e8f0">${esc(bandText)}</text>

  <rect x="716" y="262" width="388" height="40" rx="20" fill="#1e2c42" stroke="#3b82f6" stroke-width="1.5"/>
  <text x="910" y="288" text-anchor="middle" font-family="Inter" font-size="17" font-weight="700" fill="#dbeafe">${esc(categoryText)}</text>

  <!-- 3 Metric Boxes -->
  <rect x="104" y="338" width="318" height="172" rx="12" fill="#0f172a" stroke="#2a3950" stroke-width="1.5"/>
  <text x="126" y="376" font-family="Inter" font-size="15" font-weight="700" fill="#94a3b8">${esc(discSubText)}</text>
  <text x="126" y="432" font-family="Inter" font-size="34" font-weight="700" fill="#f8fafc">${esc(discValueText)}</text>
  <text x="126" y="476" font-family="Inter" font-size="15" font-weight="400" fill="#cbd5e1">Office, accommodation &amp; travel</text>

  <rect x="444" y="338" width="318" height="172" rx="12" fill="#0f172a" stroke="#2a3950" stroke-width="1.5"/>
  <text x="466" y="376" font-family="Inter" font-size="15" font-weight="700" fill="#94a3b8">DECLARED INTERESTS</text>
  <text x="466" y="432" font-family="Inter" font-size="34" font-weight="700" fill="#f8fafc">${esc(intValueText)}</text>
  <text x="466" y="476" font-family="Inter" font-size="15" font-weight="400" fill="#cbd5e1">Register of Members&apos; Interests</text>

  <rect x="784" y="338" width="320" height="172" rx="12" fill="#0f172a" stroke="#2a3950" stroke-width="1.5"/>
  <text x="806" y="376" font-family="Inter" font-size="15" font-weight="700" fill="#94a3b8">STAFFING (EXCLUDED)</text>
  <text x="806" y="432" font-family="Inter" font-size="34" font-weight="700" fill="#f8fafc">${esc(staffValueText)}</text>
  <text x="806" y="476" font-family="Inter" font-size="15" font-weight="400" fill="#cbd5e1">Caseworker &amp; office payroll</text>

  <!-- Footer -->
  <text x="64" y="592" font-family="Inter" font-size="16" font-weight="400" fill="#94a3b8">${esc(footerMetaText)}</text>
</svg>`;
}

function buildDefaultOgSvg(info) {
  const esc = tpl.escapeHtml;
  const mpCount = Number(info?.mp_count || 650).toLocaleString("en-GB");
  const ipsaPeriod = String(info?.ipsa_period || "2023–27");
  return `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0b111b"/>
      <stop offset="100%" stop-color="#131c2b"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="630" fill="url(#bg)"/>
  <rect x="0" y="0" width="1200" height="8" fill="#60a5fa"/>

  <rect x="64" y="54" width="52" height="52" rx="12" fill="#1e293b" stroke="#334155" stroke-width="2"/>
  <text x="90" y="88" text-anchor="middle" font-family="Inter" font-size="22" font-weight="700" fill="#ffffff">MP</text>
  <circle cx="109" cy="61" r="7" fill="#10b981"/>
  <text x="134" y="79" font-family="Inter" font-size="26" font-weight="700" fill="#f8fafc">MPCheckUK</text>
  <text x="134" y="104" font-family="Inter" font-size="16" font-weight="400" fill="#94a3b8">Official UK Parliament &amp; IPSA Reference</text>

  <rect x="64" y="140" width="1072" height="396" rx="16" fill="#162133" stroke="#2a3950" stroke-width="2"/>
  <rect x="64" y="140" width="10" height="396" rx="4" fill="#60a5fa"/>

  <text x="108" y="220" font-family="Inter" font-size="46" font-weight="700" fill="#f8fafc">UK MP Spending in Context</text>
  <text x="108" y="268" font-family="Inter" font-size="23" font-weight="400" fill="#cbd5e1">Neutral, peer-grouped IPSA expenses, registered interests &amp; voting records</text>

  <rect x="108" y="316" width="300" height="168" rx="12" fill="#0f172a" stroke="#2a3950" stroke-width="1.5"/>
  <text x="132" y="356" font-family="Inter" font-size="15" font-weight="700" fill="#94a3b8">COVERAGE</text>
  <text x="132" y="414" font-family="Inter" font-size="34" font-weight="700" fill="#f8fafc">${esc(mpCount)} MPs</text>
  <text x="132" y="456" font-family="Inter" font-size="15" font-weight="400" fill="#cbd5e1">Matched by Parliament ID</text>

  <rect x="432" y="316" width="320" height="168" rx="12" fill="#0f172a" stroke="#2a3950" stroke-width="1.5"/>
  <text x="456" y="356" font-family="Inter" font-size="15" font-weight="700" fill="#94a3b8">IPSA BUSINESS COSTS</text>
  <text x="456" y="414" font-family="Inter" font-size="34" font-weight="700" fill="#f8fafc">${esc(ipsaPeriod)}</text>
  <text x="456" y="456" font-family="Inter" font-size="15" font-weight="400" fill="#cbd5e1">Staffing kept strictly separate</text>

  <rect x="776" y="316" width="324" height="168" rx="12" fill="#0f172a" stroke="#2a3950" stroke-width="1.5"/>
  <text x="800" y="356" font-family="Inter" font-size="15" font-weight="700" fill="#94a3b8">VERIFIED OPEN DATA</text>
  <text x="800" y="414" font-family="Inter" font-size="34" font-weight="700" fill="#f8fafc">JSON &amp; RSS</text>
  <text x="800" y="456" font-family="Inter" font-size="15" font-weight="400" fill="#cbd5e1">Zero cookies or tracking</text>

  <text x="64" y="592" font-family="Inter" font-size="16" font-weight="400" fill="#94a3b8">mpcheck.uk  ·  Open Parliament Licence v3.0 &amp; IPSA Publication Terms</text>
</svg>`;
}

function renderSvgToPng(svg) {
  const resvg = new Resvg(svg, {
    fitTo: { mode: "width", value: 1200 },
    font: {
      fontFiles: FONT_FILES,
      loadSystemFonts: false,
      defaultFontFamily: "Inter",
    },
  });
  const rendered = resvg.render();
  return { svg, png: rendered.asPng(), width: rendered.width, height: rendered.height };
}

function renderCardPng(card) {
  return renderSvgToPng(buildOgSvg(card));
}

function renderDefaultOgPng(info) {
  return renderSvgToPng(buildDefaultOgSvg(info));
}

const isDirectCli = process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isDirectCli) {
  const input = JSON.parse(fs.readFileSync(0, "utf8"));
  const outRoot = path.resolve(input.mpRootDir);
  const manifestPath = input.manifestPath ? path.resolve(input.manifestPath) : null;
  let prevManifest = {};
  if (manifestPath && fs.existsSync(manifestPath)) {
    try {
      prevManifest = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
    } catch {
      prevManifest = {};
    }
  }
  const nextManifest = {};
  let renderedCount = 0;
  let skippedCount = 0;
  let totalBytes = 0;

  for (const card of input.cards) {
    const midStr = String(card.member_id);
    const outPath = path.join(outRoot, midStr, "og.png");
    const hash = crypto.createHash("sha256").update(JSON.stringify(card)).digest("hex");
    nextManifest[midStr] = hash;

    if (prevManifest[midStr] === hash && fs.existsSync(outPath)) {
      skippedCount += 1;
      totalBytes += fs.statSync(outPath).size;
      continue;
    }

    const { png } = renderCardPng(card);
    fs.mkdirSync(path.dirname(outPath), { recursive: true });
    fs.writeFileSync(outPath, png);
    renderedCount += 1;
    totalBytes += png.length;
  }

  if (input.defaultCard && input.defaultOutPath) {
    const defOutPath = path.resolve(input.defaultOutPath);
    const defHash = crypto.createHash("sha256").update(JSON.stringify(input.defaultCard)).digest("hex");
    nextManifest._default = defHash;
    if (prevManifest._default === defHash && fs.existsSync(defOutPath)) {
      skippedCount += 1;
      totalBytes += fs.statSync(defOutPath).size;
    } else {
      const { png } = renderDefaultOgPng(input.defaultCard);
      fs.mkdirSync(path.dirname(defOutPath), { recursive: true });
      fs.writeFileSync(defOutPath, png);
      renderedCount += 1;
      totalBytes += png.length;
    }
  }

  if (manifestPath) {
    fs.mkdirSync(path.dirname(manifestPath), { recursive: true });
    fs.writeFileSync(manifestPath, JSON.stringify(nextManifest, null, 2));
  }
  process.stdout.write(JSON.stringify({ renderedCount, skippedCount, totalBytes }));
}

export { buildDefaultOgSvg, buildOgSvg, renderCardPng, renderDefaultOgPng };
