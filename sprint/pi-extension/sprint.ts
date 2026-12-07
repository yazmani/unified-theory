/**
 * sprint: speed policies inside the pi coding agent (harness side; the proxy handles the engine side).
 *
 * Policies, chosen with SPRINT_POLICIES (comma-separated; default: all):
 *   timeout  cap every bash command at SPRINT_BASH_TIMEOUT seconds (default 120); pi sets no default timeout
 *   noscan   block searches of the whole filesystem (find /, grep -r /, locate, mdfind): one took 105 s in a run
 *   noweb    block network fetches (curl, wget, pip install, git clone): slow, and a fetch of upstream code
 *            could leak the fix being tested
 *   trim     keep a bash output to SPRINT_TRIM_BYTES (default 12000): the head and the tail, where errors and
 *            test summaries are. pi's own cap is 50 KB, which stays in context for the rest of the session and
 *            slows every later decode step
 *   clock    (opt-in) tell the agent how much of its time is gone: at 40%, 60% and 80% of SPRINT_CLOCK_MIN
 *            minutes (default 15, the bug-fix cap) a one-line note is added to the next tool result, asking it to
 *            stop once its fix works. Some models (Flint 1.1) keep verifying long after the fix is in place.
 *            Only the newest message changes, so the engine's prompt cache is untouched.
 *   snapshot (opt-in) put a short project snapshot in front of the first prompt: top-level entries, Python
 *            packages, test folders, the interpreter. Saves the first `ls` and `which` turns (the idea the
 *            Meta-Harness search found for Terminal-Bench). Measured on the main set: no gain (18/21, slower
 *            than both baselines on 8 of 21 bugs).
 *   suite    (opt-in) block pytest runs that name no test file, no `-k` and no node id: whole-suite runs were
 *            9% of main-set wall time. The agent is told to run the test files nearest its change. Measured:
 *            no gain (each block costs a turn; requests +12 to +17%).
 *   passnote (opt-in) after a source edit, when a pytest run reports passes and no failures, add one line to that
 *            result asking the agent to reply if its reproduction passes too (at most SPRINT_PASSNOTE_MAX times,
 *            default 2). 28% of main-set time came after the last source edit. Measured: main set 37 min
 *            against 44 and 57, hard set 78 against 89 and 100, at 19/21 and 9/11 (baselines 19-20 and 10);
 *            one miss followed a note, so it is not a default. Matches pytest's summary line only.
 *
 * SPRINT_LOG: a file that gets one JSON line per action taken (load, block, timeout, trim), counts only, no text.
 *
 * Load it with `pi -e sprint/pi-extension/sprint.ts`, or list it under "extensions" in pi's settings.json.
 */
import { appendFileSync, existsSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { type ExtensionAPI, isToolCallEventType } from "@earendil-works/pi-coding-agent";

const enabled = new Set((process.env.SPRINT_POLICIES ?? "timeout,noscan,noweb,trim").split(",").map((s) => s.trim()));
const TIMEOUT = Number(process.env.SPRINT_BASH_TIMEOUT ?? 120);
const TRIM = Number(process.env.SPRINT_TRIM_BYTES ?? 12000);
const CLOCK_MIN = Number(process.env.SPRINT_CLOCK_MIN ?? 15);
const START = Date.now();   // pi runs one process per attempt: loading the extension starts the clock
const MARKS: [number, string][] = [
  [0.4, "Once your fix works on your reproduction, stop and reply. Do not run broad test suites or add extra checks."],
  [0.6, "If your fix works, reply now."],
  [0.8, "The attempt ends soon. Make sure your fix is in place and reply now."],
];
let marksDone = 0;
function clockNote(): string | null {
  if (!enabled.has("clock")) return null;
  const used = (Date.now() - START) / 60000;
  let note: string | null = null;
  while (marksDone < MARKS.length && used >= MARKS[marksDone][0] * CLOCK_MIN) {
    note = `[Time check: ${Math.floor(used)} of ${CLOCK_MIN} minutes used. ${MARKS[marksDone][1]}]`;
    marksDone++;
  }
  if (note) log("clock", { minutes: Math.round(used * 10) / 10, mark: marksDone });
  return note;
}
function log(action: string, extra: Record<string, unknown> = {}) {
  if (process.env.SPRINT_LOG) appendFileSync(process.env.SPRINT_LOG, JSON.stringify({ t: Date.now() / 1000, action, ...extra }) + "\n");
}

// Is this command a search (find, recursive grep, locate) over the filesystem rather than the project?
function wideScan(cmd: string, cwd: string): boolean {
  if (/\b(?:locate|mdfind)\b/.test(cmd)) return true;
  for (const seg of cmd.split(/[|;&]+/)) {
    const words = seg.trim().split(/\s+/);
    const isFind = words[0] === "find" || words[0] === "sudo" && words[1] === "find";
    const isRec = /^(?:grep|rg|ag)$/.test(words[0]) && (words[0] !== "grep" || words.some((w) => /^-\w*[rR]/.test(w)));
    if (!isFind && !isRec) continue;
    for (const w of words.slice(1)) {
      const p = w.replace(/^["']|["']$/g, "");
      if (p === "/" || p === "~" || p === "~/" || p === "$HOME" || p === "$HOME/") return true;
      if (/^\/(?:usr|opt|Library|System|Users|private|var|etc|Applications|Volumes)(?:\/|$)/.test(p) && !p.startsWith(cwd)) return true;
    }
  }
  return false;
}
// pytest with nothing that narrows it: no test file, no node id, no -k / -m / --lf.
function broadPytest(cmd: string): boolean {
  for (const seg of cmd.split(/[|;&\n]+/)) {
    const m = seg.match(/^\s*(?:\w+=\S+\s+)*(?:\S*python[\d.]*\s+-m\s+pytest|(?:\S*\/)?(?:pytest|py\.test))(?=\s|$)(.*)$/);
    if (!m) continue;
    const args = m[1].trim().split(/\s+/).filter(Boolean);
    if (args.some((w) => /^(?:-k|-m|--lf|--last-failed|--co|--collect-only)/.test(w))) continue;
    if (args.some((w) => !w.startsWith("-") && (/\.py\b/.test(w) || w.includes("::")))) continue;
    return true;
  }
  return false;
}
const isTestPath = (p: string) => /(?:^|\/)tests?\//.test(p) || /(?:^|\/)(?:test_[^/]*|[^/]*_test|conftest)\.py$/.test(p);
const PASSNOTE_MAX = Number(process.env.SPRINT_PASSNOTE_MAX ?? 2);

function snapshot(cwd: string): string {
  const skip = new Set([".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox"]);
  const dir = (d: string) => { try { return readdirSync(d, { withFileTypes: true }); } catch { return []; } };
  const top = dir(cwd).filter((e) => !skip.has(e.name)).sort((a, b) => a.name.localeCompare(b.name));
  const names = top.slice(0, 40).map((e) => (e.isDirectory() ? e.name + "/" : e.name));
  const pkgs: string[] = [], tests: string[] = [];
  for (const base of ["", "src", "lib"]) {
    for (const e of dir(join(cwd, base))) {
      if (!e.isDirectory() || skip.has(e.name)) continue;
      const rel = base ? `${base}/${e.name}` : e.name;
      if (/^tests?$/.test(e.name)) tests.push(`${rel}/ (${dir(join(cwd, rel)).filter((f) => /^test_.*\.py$/.test(f.name)).length} test files at its top level)`);
      else if (existsSync(join(cwd, rel, "__init__.py"))) pkgs.push(rel + "/");
    }
  }
  const py = existsSync(join(cwd, ".venv/bin/python")) ? ".venv/bin/python" : "none found in .venv";
  const lines = [`Top level: ${names.join("  ")}${top.length > 40 ? `  ... (${top.length - 40} more)` : ""}`];
  if (pkgs.length) lines.push(`Python packages: ${pkgs.join("  ")}`);
  if (tests.length) lines.push(`Tests: ${tests.join("  ")}`);
  lines.push(`Interpreter: ${py}`);
  try { if (statSync(join(cwd, ".git")).isDirectory()) lines.push("Git repository: yes (use `git diff` to review your change)"); } catch { /* not a repository */ }
  return `[Project snapshot of ${cwd}]\n${lines.join("\n")}`;
}

const WEB = [/\b(?:curl|wget)\b/, /\bpip3?\s+install\b/, /\buv\s+(?:pip\s+install|add)\b/, /\bgit\s+clone\b/, /\bnpm\s+(?:i|install)\b/];

export default function (pi: ExtensionAPI) {
  log("load", { policies: [...enabled] });
  let sourceEdits = 0, passNotes = 0, snapshotDone = false;

  pi.on("before_agent_start", async (event, ctx) => {
    if (!enabled.has("snapshot") || snapshotDone || event.messageType !== "user") return;
    snapshotDone = true;
    const text = snapshot(ctx.cwd);
    log("snapshot", { chars: text.length });
    return { message: { customType: "sprint-snapshot", content: text, display: false } };
  });

  pi.on("tool_call", async (event, ctx) => {
    if (event.toolName === "edit" || event.toolName === "write") {
      const p = String((event.input as any)?.path ?? "");
      if (p && !isTestPath(p) && /\.py$/.test(p)) sourceEdits++;
      return;
    }
    if (!isToolCallEventType("bash", event)) return;
    const cmd = event.input.command ?? "";
    if (enabled.has("suite") && broadPytest(cmd)) {
      log("block-suite");
      return { block: true, reason: "Whole-suite pytest runs are blocked here (they take most of the test time). Run only the test file or files nearest your change, for example `.venv/bin/python -m pytest tests/test_x.py -q -x 2>&1 | tail -15`." };
    }
    if (enabled.has("noscan") && wideScan(cmd, ctx.cwd)) {
      log("block-scan");
      return { block: true, reason: "Searching outside the project is blocked here (it takes minutes). Search the project directory (.) or its .venv instead." };
    }
    if (enabled.has("noweb") && WEB.some((re) => re.test(cmd))) {
      log("block-web");
      return { block: true, reason: "Network access is blocked here. Work with the code in this directory and its .venv." };
    }
    if (enabled.has("timeout") && (event.input.timeout === undefined || event.input.timeout > TIMEOUT)) {
      log("timeout", { asked: event.input.timeout ?? null });
      event.input.timeout = TIMEOUT;
    }
  });

  pi.on("tool_result", async (event) => {
    let parts: any[] = event.content ?? [];
    let changed = false;
    if (enabled.has("trim") && event.toolName === "bash" && parts.every((p: any) => p.type === "text")) {
      const text = parts.map((p: any) => p.text).join("");
      if (Buffer.byteLength(text) > TRIM) {
        const head = text.slice(0, Math.floor(TRIM / 3));
        const tail = text.slice(text.length - Math.floor((2 * TRIM) / 3));
        const cut = text.length - head.length - tail.length;
        log("trim", { chars: text.length, cut });
        parts = [{ type: "text", text: `${head}\n[... ${cut} characters cut by sprint; narrow the command (grep, head, tail, -q) to see them ...]\n${tail}` }];
        changed = true;
      }
    }
    if (enabled.has("passnote") && event.toolName === "bash" && sourceEdits > 0 && passNotes < PASSNOTE_MAX
        && /\bpytest\b/.test(String((event.input as any)?.command ?? ""))) {
      const text = parts.filter((p: any) => p.type === "text").map((p: any) => p.text).join("");
      if (/\b\d+ passed\b/.test(text) && !/\b\d+ (?:failed|errors?)\b/.test(text)) {
        passNotes++;
        log("passnote", { n: passNotes, edits: sourceEdits });
        parts = [...parts, { type: "text", text: "\n[These tests pass. If your reproduction of the bug now passes too, reply now. Do not add new tests or run wider suites.]" }];
        changed = true;
      }
    }
    const note = clockNote();
    if (note) {
      parts = [...parts, { type: "text", text: `\n${note}` }];
      changed = true;
    }
    if (changed) return { content: parts };
  });
}
