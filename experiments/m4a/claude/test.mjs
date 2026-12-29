// M4a user experiment (Claude Code). node experiments/m4a/claude/test.mjs
// Runs real solves through ./eidos once, then tests every implementation against them.
import { call, judge } from "./eidos.mjs";
import { implementations } from "./tree.mjs";
import { writeFileSync, mkdirSync } from "node:fs";

const OUT = new URL("./out/", import.meta.url);
mkdirSync(OUT, { recursive: true });
const log = [];
const note = (...a) => { const s = a.join(" "); log.push(s); console.log(s); };
const base = { apiVersion: "1", timeoutMs: 10000, maxOutputBytes: 4194304 };

async function main() {
  const caps = await call({ apiVersion: "1", op: "capabilities" });
  if (caps.verdict !== "complete") throw new Error("capabilities: " + caps.why);
  const profiles = caps.response.capabilities.limits.profiles;
  const snap = {};
  for (const p of new Set(profiles.map(p => p.path))) {
    const r = await call({ apiVersion: "1", op: "commands", path: p });
    if (r.verdict !== "complete") throw new Error("commands: " + r.why);
    snap[p] = r.response;
  }
  // One real solve per advertised profile, sequential (the tool is a local shared resource).
  const solves = {};
  for (const p of profiles) {
    const kind = snap[p.path].commands[p.commandIndex].kind;
    const key = `${p.path}#${p.commandIndex}/${p.maxCases}`;
    const q = { ...base, op: "solve", path: p.path, snapshotId: snap[p.path].snapshotId, commandIndex: p.commandIndex, maxCases: p.maxCases };
    const r = await call(q);
    solves[key] = { kind, ...r };
    writeFileSync(new URL(`solve-${p.path}-${p.commandIndex}-${p.maxCases}.json`, OUT), r.raw);
    note(`solve ${key} (${kind}) exit=${r.code} ${r.elapsedMs}ms -> ${r.verdict}`,
         r.response ? `${r.response.search}/${r.response.completion} cases=${r.response.caseCount}` : r.why);
  }

  // Tests. Oracles come only from the data: relations for run, the witness for check.
  for (const impl of implementations) {
    const failures = [], partial = [], noData = [], unusable = [];
    for (const [key, s] of Object.entries(solves)) {
      if (s.verdict === "inconclusive" || s.verdict === "failed") { unusable.push(key); continue; }
      if (s.cases.length === 0) { noData.push(key); continue; }
      if (s.verdict === "partial") partial.push(key);
      for (const c of s.cases) {
        const t = impl.fromCase(c);
        const hasLeft = new Set(c.relations.find(r => r.field === "Node.left").tuples.map(([a]) => a));
        const expectEvery = c.atoms.every(a => hasLeft.has(a.id));
        if (s.kind === "check") {
          const w = c.witnesses.find(w => w.name === "$EveryNodeHasLeft_n").atoms[0];
          if (impl.everyNodeHasLeft(t) !== false) failures.push(`${key} ${c.id}: counterexample but everyNodeHasLeft=true`);
          else if (!impl.nodesWithoutLeft(t).includes(w)) failures.push(`${key} ${c.id}: witness ${w} not in nodesWithoutLeft`);
        } else {
          if (impl.everyNodeHasLeft(t) !== expectEvery) failures.push(`${key} ${c.id}: everyNodeHasLeft != relation oracle`);
          if (t.size !== c.atoms.length) failures.push(`${key} ${c.id}: node count ${t.size} != ${c.atoms.length}`);
        }
      }
    }
    const verdict = failures.length ? "FAIL" : unusable.length ? "INCONCLUSIVE" : partial.length ? "PASS (partial data in " + partial.join(",") + ")" : "PASS";
    note(`impl ${impl.name}: ${verdict}; failures=${failures.length}${noData.length ? "; no cases from " + noData.join(",") : ""}`);
    failures.slice(0, 3).forEach(f => note("   ", f));
  }

  // Failure handling with the real tool.
  const run64 = { ...base, op: "solve", path: "binary-tree.als", snapshotId: snap["binary-tree.als"].snapshotId, commandIndex: 0, maxCases: 64 };
  for (const [label, q, opts] of [
    ["caller timeout 2000ms", run64, { callerTimeoutMs: 2000 }],
    ["disconnect (SIGKILL ./eidos) at 5000ms", run64, { killAfterMs: 5000 }],
    ["unsupported profile maxCases=3", { ...run64, maxCases: 3 }, {}],
    ["stale snapshotId", { ...run64, snapshotId: "0".repeat(64) }, {}],
    ["broken JSON on stdin", null, {}],
  ]) {
    const r = q ? await call(q, opts) : await call("not json", opts);
    note(`fault ${label}: exit=${r.code} signal=${r.signal} ${r.elapsedMs}ms -> ${r.verdict}`,
         r.response?.error ? r.response.error.code : r.why ?? "", JSON.stringify(r.stderr.trim()));
  }

  // Client rules on crafted responses (no tool call).
  const ok = solves["binary-tree.als#0/2"].raw;
  const r0 = JSON.parse(ok);
  for (const [label, code, raw] of [
    ["exit 0 but error field", 0, JSON.stringify({ ...r0, error: { code: "TIMEOUT" } }) + "\n"],
    ["truncated output", 0, ok.slice(0, 200)],
    ["two documents", 0, ok + ok],
    ["case_limit but exit 2", 2, ok],
    ["kind flipped to counterexample", 0, ok.replaceAll('"instance"', '"counterexample"')],
    ["caseCount inflated", 0, ok.replace('"caseCount":2', '"caseCount":3')],
  ]) note(`client ${label}: ${judge(run64.maxCases === 64 ? { ...run64, maxCases: 2 } : run64, code, null, raw).verdict}`);

  writeFileSync(new URL("results.txt", OUT), log.join("\n") + "\n");
}

main().catch(e => { console.error("experiment aborted:", e.message); process.exit(1); });
