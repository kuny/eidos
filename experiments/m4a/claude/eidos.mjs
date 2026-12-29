// Caller-side client for ./eidos, written only from README and the tool's self-description.
// Returns {verdict, ...}: complete | partial | failed | inconclusive. Never upgrades a state.
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import path from "node:path";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");

export function call(request, { callerTimeoutMs = 120000, killAfterMs = null } = {}) {
  return new Promise(resolve => {
    const started = Date.now();
    const child = spawn("./eidos", [], { cwd: ROOT, stdio: ["pipe", "pipe", "pipe"] });
    const out = [], err = [];
    let killedBy = null;
    const kill = why => { if (child.exitCode === null && !killedBy) { killedBy = why; child.kill("SIGKILL"); } };
    const t1 = setTimeout(() => kill("callerTimeout"), callerTimeoutMs);
    const t2 = killAfterMs === null ? null : setTimeout(() => kill("disconnect"), killAfterMs);
    child.stdout.on("data", d => out.push(d));
    child.stderr.on("data", d => err.push(d));
    child.on("error", e => { killedBy = killedBy || "spawn:" + e.code; });
    child.on("close", (code, signal) => {
      clearTimeout(t1); if (t2) clearTimeout(t2);
      const raw = Buffer.concat(out).toString("utf8");
      resolve({ request, code, signal, killedBy, raw, stderr: Buffer.concat(err).toString("utf8"),
                elapsedMs: Date.now() - started, ...judge(request, code, killedBy, raw) });
    });
    child.stdin.end(JSON.stringify(request));
  });
}

const KIND = { run: "instance", check: "counterexample" };

// README rules: exit 0 still needs completion; exhausted -> data, case_limit -> partialData;
// exit 2 = structured failure, never complete; exit 3, disconnect, missing response,
// contradiction with request or exit code -> inconclusive, discard everything.
export function judge(q, code, killedBy, raw) {
  const bad = why => ({ verdict: "inconclusive", why });
  if (killedBy) return bad(killedBy);
  if (code === 3) return bad("delivery failure (exit 3)");
  if (code !== 0 && code !== 2) return bad("unexpected exit " + code);
  const lines = raw.split("\n");
  if (lines.length !== 2 || lines[1] !== "") return bad("not exactly one document");
  let r;
  try { r = JSON.parse(lines[0]); } catch { return bad("invalid JSON"); }
  if (r.apiVersion !== "1") return bad("apiVersion");
  if ((code === 2) !== ("error" in r)) return bad("exit code contradicts error field");
  if (r.op !== (["commands", "solve", "capabilities", "schema"].includes(q.op) ? q.op : null)) return bad("op mismatch");
  if (q.op !== "solve") return code === 0 ? { verdict: "complete", response: r } : { verdict: "failed", response: r };
  const doc = r.data ?? r.partialData ?? null;
  const n = doc ? doc.cases.length : 0;
  if (r.caseCount !== n) return bad("caseCount mismatch");
  if ("data" in r && "partialData" in r) return bad("both data and partialData");
  if (r.audit) {
    const a = r.audit;
    if (a.snapshotId !== q.snapshotId || a.index !== q.commandIndex || a.maxCases !== q.maxCases) return bad("audit does not match request");
    if (doc && doc.cases.some(c => c.kind !== KIND[a.kind])) return bad("case kind does not match command kind");
  }
  if (doc && doc.cases.some((c, i) => c.id !== `case-${String(i + 1).padStart(3, "0")}`)) return bad("case ids");
  if (code === 2) return { verdict: "failed", response: r, cases: [] }; // partialData is not used for a verdict
  if (r.completion === "exhausted" && "data" in r && n < q.maxCases) return { verdict: "complete", response: r, cases: r.data.cases };
  if (r.completion === "case_limit" && "partialData" in r && n === q.maxCases) return { verdict: "partial", response: r, cases: r.partialData.cases };
  return bad("exit 0 with completion " + r.completion);
}
