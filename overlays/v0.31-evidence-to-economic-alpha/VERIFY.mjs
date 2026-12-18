import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const manifestPath = path.join(here, "SHA256.json");
const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
const entries = Object.entries(manifest.files || manifest);

// 1. Disallow Pine originals, raw vendor archives, secrets, or .env inside overlay
const badExt = /\.(ps|zip|npz|parquet|grid|bi5|gz)$/i;
const badName = /(?:^|[/_.-])r6(?:[/_.-]|$)|hold.?out|sealed|protected|credentials?|secret|\.env/i;
const diskFiles = [];
for (const name of fs.readdirSync(here)) {
  const full = path.join(here, name);
  const st = fs.statSync(full);
  if (!st.isFile()) throw new Error(`Unexpected subdirectory or non-file in overlay: ${name}`);
  if (badExt.test(name) || badName.test(name)) {
    throw new Error(`Forbidden artifact leaked into overlay: ${name}`);
  }
  if (name !== "SHA256.json") diskFiles.push(name);
}

// 2. Verify SHA-256 and exact byte count for every file
const manifestNames = new Set(entries.map(([k]) => k));
for (const f of diskFiles) {
  if (!manifestNames.has(f)) throw new Error(`Unindexed file not present in SHA256.json: ${f}`);
}
let matches = 0;
for (const [rel, meta] of entries) {
  const target = path.join(here, rel);
  const buf = fs.readFileSync(target);
  const expectedBytes = typeof meta === "object" ? meta.bytes : null;
  const expectedSha = typeof meta === "object" ? meta.sha256 : meta;
  if (expectedBytes !== null && buf.length !== expectedBytes) {
    throw new Error(`Byte length mismatch on ${rel}: got ${buf.length}, expected ${expectedBytes}`);
  }
  const actualSha = crypto.createHash("sha256").update(buf).digest("hex");
  if (actualSha !== expectedSha) {
    throw new Error(`SHA256 mismatch on ${rel}: got ${actualSha}, expected ${expectedSha}`);
  }
  matches += 1;
}

// 3. Execute P0 adversarial regression suite
execFileSync(process.execPath, [path.join(here, "TEST_P0_ADVERSARIAL.mjs")], { stdio: "pipe" });

// 4. Verify governance, accounting, and Q37 prospective invariants
const ckpt = JSON.parse(fs.readFileSync(path.join(here, "CHECKPOINT.json"), "utf8"));
const acct = JSON.parse(fs.readFileSync(path.join(here, "ACCOUNTING_RECEIPT.json"), "utf8"));
const health = JSON.parse(fs.readFileSync(path.join(here, "ALPHA_HEALTH_AND_PROSPECTIVE.json"), "utf8"));
const catalog = JSON.parse(fs.readFileSync(path.join(here, "PINE_PROVENANCE_AND_CAUSALITY_CATALOG.json"), "utf8"));
const audit = JSON.parse(fs.readFileSync(path.join(here, "INDEPENDENT_AUDIT_RECEIPT.json"), "utf8"));

if (ckpt.authority !== 0 || ckpt.official_promotions !== 0) {
  throw new Error("Governance breach: authority and official_promotions must be 0");
}
if (ckpt.final_batch_status !== "RESEARCH_BATCH_COMPLETE" || ckpt.live_trading_ready !== false) {
  throw new Error("Checkpoint final_batch_status / live_trading_ready invariant broken");
}
if (Object.keys(health.lifecycle_classifications || {}).length < 10) {
  throw new Error("Missing lifecycle_classifications in ALPHA_HEALTH_AND_PROSPECTIVE.json");
}
if (audit.final_audit_verdict !== "PASS") {
  throw new Error(`Independent audit verdict must be PASS, got ${audit.final_audit_verdict}`);
}
if (health.prospective_untouched_contract_preserved.uid !== "Q37-T28-TRI-GROUP-P0" ||
    health.prospective_untouched_contract_preserved.status !== "PREPARED_NOT_ACTIVATED" ||
    health.prospective_untouched_contract_preserved.T0 !== null ||
    health.prospective_untouched_contract_preserved.eligible_days !== 0) {
  throw new Error("Q37-T28-TRI-GROUP-P0 invariant broken");
}
if (acct.n2_two_leg_collateral_and_margin.forced_liquidations !== 0) {
  throw new Error("Unexpected N2 liquidation");
}
if (acct.portfolio_common_ledger.max_accounting_residual_mix_minus_base_minus_sleeve > 1e-12) {
  throw new Error("Portfolio accounting residual > 1e-12");
}
if (catalog.verified_count !== 21 || catalog.catalog.length !== 21) {
  throw new Error("Pine 21 catalog completeness check failed");
}

console.log(`${matches} exact matches; audit only, not a trading action`);
