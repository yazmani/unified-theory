/**
 * sprint: speed policies for the pi coding agent. One file, no dependencies, nothing tied to a model, a language or
 * a machine: every policy is chosen by name and every number has an environment variable.
 *
 * Load it with `pi -e path/to/sprint.ts`, copy it to `~/.pi/agent/extensions/`, or list it under "extensions" in
 * pi's settings.json.
 *
 * SPRINT_POLICIES: comma-separated names (default `timeout,noscan,trim`; `all` for every policy, empty for none).
 *
 *   On by default: they only remove waste.
 *   timeout   cap every shell command at SPRINT_BASH_TIMEOUT seconds (default 120). pi sets no limit of its own, so
 *             one hanging command can hold a session for good.
 *   noscan    block file searches (find, recursive grep, rg, ag, fd, locate, mdfind) over the whole disk, a home
 *             folder or a parent of the project: they take minutes. SPRINT_SCAN=outside blocks every search target
 *             outside the project (for sandboxed or benchmark runs).
 *   trim      keep a shell output to SPRINT_TRIM_BYTES (default 12000): the head and the tail, where errors and test
 *             summaries are. A long output stays in context for the rest of the session and slows every later step.
 *
 *   Opt-in, for runs without network or with a sandbox:
 *   noweb     block network commands (curl, wget, package installs, git clone/fetch/pull).
 *   denied    when a command fails on a path outside the project that the system refuses (sandbox, read-only
 *             mount), add one line to the result saying where scratch files can go, at most SPRINT_DENIED_MAX times
 *             (default 3). Without it a model retries the same place.
 *
 *   Opt-in, for tasks with a time limit:
 *   slowtest  stop the slow-test spiral: a test run cut by the time cap is followed by the same run in the
 *             background and `sleep 100; tail log` polls. A timed-out command gets one line saying what to run
 *             instead; a test run started in the background is blocked; a `sleep` longer than SPRINT_SLEEP_MAX
 *             seconds (default 20) is blocked.
 *   clock     tell the agent how much of its time is gone: at 40%, 60% and 80% of SPRINT_CLOCK_MIN minutes (default
 *             15), counted from the user's prompt, a one-line note is added to the next tool result.
 *   passnote  after a source edit, when a test run reports passes and no failures, add one line asking the agent to
 *             reply if its own reproduction passes too (at most SPRINT_PASSNOTE_MAX times, default 2).
 *
 *   Opt-in, measured without a gain on our bug-fix sets (see sprint/README.md); kept for other setups:
 *   snapshot  put a short project snapshot (top-level entries, project type, test folders) before the first prompt.
 *   suite     block pytest runs that name no test file, node id or `-k` (pytest only).
 *   review    when the agent first tries to stop, ask it once to check its fix against the request (at most
 *             SPRINT_REVIEW_MAX times, default 1; with SPRINT_CLOCK_MIN set, not after 75% of that time).
 *
 * Every note is appended to the newest tool result only, so the engine's prompt cache keeps matching.
 * SPRINT_LOG: a file that gets one JSON line per action taken (counts only, no command or output text).
 * Written for POSIX shells (macOS, Linux, WSL); not tested on native Windows paths.
 */
import { appendFileSync, existsSync, mkdtempSync, readdirSync, realpathSync, rmSync, statSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { join, resolve, sep } from "node:path";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

export const POLICIES = ["timeout", "noscan", "trim", "noweb", "denied", "slowtest", "clock", "passnote", "snapshot", "suite", "review"];
const DEFAULT_POLICIES = "timeout,noscan,trim";

function num(name: string, fallback: number): number {
  const v = Number(process.env[name]);
  return process.env[name] !== undefined && process.env[name] !== "" && Number.isFinite(v) && v >= 0 ? v : fallback;
}
function log(action: string, extra: Record<string, unknown> = {}) {
  const file = process.env.SPRINT_LOG;
  if (!file) return;
  try { appendFileSync(file, JSON.stringify({ t: Date.now() / 1000, action, ...extra }) + "\n"); } catch { /* a log that cannot be written must not stop the agent */ }
}

// ---- shell commands -------------------------------------------------------------------------------------------

// The simple commands of a shell line, each as words, without what only wraps a command (`sudo`, `X=1`, `timeout 30`).
const WRAPPER = /^(?:sudo|time|command|exec|nice|nohup|env|xargs|builtin|then|do|else|!)$/;
const TOKEN = /(?:[^\s"'|;&()`]+|"(?:[^"\\]|\\.)*"|'[^']*')+|[|;&()`]+/g;   // a word (quotes kept), or operators
const unquote = (w: string) => w.replace(/^["']|["']$/g, "");
export function commands(cmd: string): string[][] {
  const out: string[][] = [];
  const end = (words: string[]) => {
    let i = 0;
    for (; i < words.length; i++) {
      if (/^\w+=/.test(words[i]) || WRAPPER.test(words[i]) || /^-/.test(words[i]) && i > 0) continue;
      if (words[i] === "timeout" || words[i] === "gtimeout") { i++; while (i < words.length && /^-/.test(words[i])) i++; continue; }
      break;
    }
    if (i >= words.length) return;
    const tool = words[i].replace(/^.*\//, ""), args = words.slice(i + 1);
    out.push([tool, ...args]);
    const c = /^(?:ba|z|da)?sh$/.test(tool) ? args.findIndex((w) => /^-\w*c$/.test(w)) : -1;   // sh -c "..."
    if (c >= 0 && args[c + 1]) out.push(...commands(unquote(args[c + 1])));
  };
  let heredoc: string | null = null;   // the text of a here-document is data, not commands
  for (const line of cmd.split("\n")) {
    if (heredoc !== null) { if (line.trim() === heredoc) heredoc = null; continue; }
    heredoc = line.match(/(?<!<)<<(?!<)-?\s*["']?([A-Za-z_]\w*)["']?/)?.[1] ?? null;
    let words: string[] = [];
    for (const t of line.match(TOKEN) ?? []) {
      if (/^[|;&()`]+$/.test(t)) { end(words); words = []; } else words.push(t);
    }
    end(words);
  }
  return out;
}
const inside = (p: string, dir: string) => p === dir || p.startsWith(dir.endsWith(sep) ? dir : dir + sep);
const real = (p: string) => { try { return realpathSync(p); } catch { return p; } };
// A folder that exists; one the system will not let us look at counts as existing.
function isDir(p: string): boolean {
  try { return statSync(p).isDirectory(); } catch (e: any) { return e?.code === "EACCES" || e?.code === "EPERM"; }
}

// noscan: the folder a search command would walk, when that is the whole disk, a home folder or a parent of the
// project (scope "roots"), or anything outside the project (scope "outside"). null when the search is fine.
const SEARCH = /^(?:find|fd|fdfind|rg|ag|ack|grep|egrep|fgrep)$/;
const TAKES_VALUE = /^(?:-[ABCmgtTj]|--(?:include|exclude|exclude-dir|max-count|glob|type|max-depth|context|after-context|before-context))$/;
// The words of a search command that name where it looks: all of them for find, those after the pattern for the rest.
function targets(tool: string, args: string[]): string[] {
  if (tool === "find") return args;
  const out: string[] = [];
  let pattern = false;
  for (let i = 0; i < args.length; i++) {
    if (/^(?:-e|-f|--regexp|--file)$/.test(args[i])) { pattern = true; i++; }
    else if (TAKES_VALUE.test(args[i])) i++;
    else if (args[i].startsWith("-")) continue;
    else if (!pattern) pattern = true;
    else out.push(args[i]);
  }
  return out;
}
export function wideScan(cmd: string, cwd: string, scope = "roots"): string | null {
  const home = homedir();
  const mine = [cwd, real(cwd)];
  const temp = [tmpdir(), "/tmp", "/var/tmp"].flatMap((d) => [d, real(d)]);   // macOS keeps them under another name
  for (const [tool, ...args] of commands(cmd)) {
    if (/^(?:locate|plocate|mdfind)$/.test(tool)) return "the file index of the whole disk";
    if (!SEARCH.test(tool)) continue;
    if (/grep$/.test(tool) && !args.some((w) => /^-[A-Za-z]*[rR]/.test(w) || /^--(?:dereference-)?recursive$/.test(w))) continue;
    for (const w of targets(tool, args)) {
      const raw = unquote(w).replace(/^~(?=\/|$)/, home).replace(/^\$(?:HOME\b|\{HOME\})/, home);
      if (!raw.startsWith("/")) continue;
      const p = resolve(raw);
      if (mine.some((d) => inside(p, d))) continue;
      if (mine.some((d) => inside(d, p))) return p;                      // a parent of the project
      if (temp.some((d) => inside(p, d))) continue;
      const shallow = p.split("/").filter(Boolean).length <= 2 || inside(home, p);
      if ((scope === "outside" || shallow) && isDir(p)) return p;
    }
  }
  return null;
}

// noweb: commands that need the network.
const NET = new RegExp("^(?:" + [
  "(?:curl|wget|aria2c)\\b",
  "(?:\\S*python[\\d.]*\\s+-m\\s+)?pip[\\d.]*\\s+(?:install|download)\\b",
  "uv\\s+(?:pip\\s+install|add)\\b",
  "git\\s+(?:-\\S+\\s+\\S+\\s+)*(?:clone|fetch|pull)\\b",
  "(?:npm|pnpm|yarn|bun)\\s+(?:i|install|add|ci)\\b",
  "(?:cargo\\s+(?:install|add)|go\\s+(?:get|install)|gem\\s+install|bundle\\s+install|composer\\s+(?:install|require))\\b",
  "(?:brew|apt|apt-get|dnf|yum|apk|pacman|conda|mamba)\\s+(?:install|add|-S)\\b",
].join("|") + ")");
// A fetch from this machine (a file:// index, a dev server on localhost) is not network access.
const URL = /^(?:-{0,2}[\w.+-]+=)?(?:(?:https?|ftp|file|git|ssh):\/\/|(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\])(?::\d+)?(?:\/|$))/;
const LOCAL_URL = /^(?:-{0,2}[\w.+-]+=)?(?:file:\/\/|(?:https?:\/\/)?(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\])(?::\d+)?(?:\/|$))/;
function local(words: string[]): boolean {
  const urls = words.map(unquote).filter((w) => URL.test(w));
  return words.includes("--no-index") || urls.length > 0 && urls.every((w) => LOCAL_URL.test(w));
}
export const netCommand = (cmd: string) => commands(cmd).some((words) => NET.test(words.join(" ")) && !local(words));

// Test runners, for slowtest and passnote.
const TEST_CMD = new RegExp([
  "\\b(?:pytest|py\\.test|tox|nox|unittest|nose2|jest|vitest|mocha|ava|playwright|cypress|rspec|phpunit|ctest|gotestsum)\\b",
  "\\b(?:npm|pnpm|yarn|bun)\\s+(?:run\\s+)?test\\b",
  "\\b(?:go|cargo|dotnet|swift|mix|deno|zig|flutter|dart|bun|sbt|lein|stack|cabal)\\s+test\\b",
  "\\b(?:mvnw?|gradlew?|make|rake|ninja|bazel|just|ant)\\b[^|;&\\n]*\\b(?:test|check|verify)\\b",
  "\\bmanage\\.py\\s+test\\b",
].join("|"));
export const isTestCommand = (cmd: string) => TEST_CMD.test(cmd);
const BACKGROUND = /\b(?:nohup|disown|setsid)\b|(?<![&>|])&(?![&>])/;
export const backgroundTest = (cmd: string) => TEST_CMD.test(cmd) && BACKGROUND.test(cmd);
export function longestSleep(cmd: string): number {
  let max = 0;
  for (const m of cmd.matchAll(/(?:^|[\s;&|(])sleep\s+(\d+(?:\.\d+)?)([smh]?)(?=$|[\s;&|)])/g)) {
    max = Math.max(max, Number(m[1]) * (m[2] === "m" ? 60 : m[2] === "h" ? 3600 : 1));
  }
  return max;
}
// How to run fewer tests, in the words of the runner the agent last used.
export function narrow(cmd: string): string {
  const how =
    /\b(?:pytest|py\.test)\b/.test(cmd) ? "one test file with `-x -q`, or single tests with `path/to/test_file.py::test_name` or `-k name`"
    : /\bgo\s+test\b/.test(cmd) ? "one package, with `-run TestName` for single tests"
    : /\bcargo\s+test\b/.test(cmd) ? "single tests with `cargo test name_of_test`"
    : /\b(?:jest|vitest|mocha)\b|\b(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?test\b/.test(cmd) ? "one test file, or single tests with `-t name`"
    : "one test file, or single tests selected by name";
  return `Run only the tests nearest your change, in the foreground: ${how}.`;
}
// pytest with nothing that narrows it: no test file, no node id, no -k / -m / --lf.
export function broadPytest(cmd: string): boolean {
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
// passnote: does this output say that tests ran and none failed? Summary lines of the common runners.
const PASSED = /\b[1-9]\d* (?:passed|passing)\b|\btest result: ok\b|^ok\s+\S+\s+[\d.]+s|^(?:PASS|OK)\b|\bTests run: [1-9]\d*, Failures: 0, Errors: 0\b|\b[1-9]\d* examples?, 0 failures\b|\bBUILD SUCCESS/m;
const FAILED = /\b[1-9]\d* (?:failed|failing|failures?|errors?|errored)\b|\bFAIL(?:ED|URES?)?\b|\b(?:Failures|Errors): [1-9]|\bnot ok\b/;
export const testsPassed = (output: string) => PASSED.test(output) && !FAILED.test(output);

// ---- files ----------------------------------------------------------------------------------------------------

const TEST_DIR = /(?:^|\/)(?:tests?|testing|__tests__|specs?|e2e)\//i;
const TEST_FILE = /(?:^|\/)(?:test_[^/]*|[^/]*_test|[^/]*[.-](?:test|spec)|[^/]*Tests?|conftest)\.[A-Za-z0-9]+$/;
export const isTestPath = (p: string) => TEST_DIR.test(p) || TEST_FILE.test(p);
// An edit that can change behaviour: not a test, not prose.
export const isSourcePath = (p: string) => p !== "" && !isTestPath(p) && !/\.(?:md|markdown|rst|txt|adoc|log)$/i.test(p);

// denied: the path a failed command was refused, when it is absolute and outside the project. The messages are the
// ones the system gives for a sandbox, missing rights and a read-only mount, as shells, Python and Node print them.
const REFUSED = "(?:Operation not permitted|Permission denied|Read-only file system)";
const REFUSED_PATH = [
  new RegExp(`(?:^|[\\s'"(])(\\/[^\\s:'"]*)['"]?: (?:\\[Errno \\d+\\] )?${REFUSED}`, "gm"),   // bash: /tmp/x.py: Operation not permitted
  new RegExp(`${REFUSED}: ['"](\\/[^'"]+)['"]`, "g"),                                          // PermissionError: ...: '/tmp/x'
  /\b(?:EPERM|EACCES|EROFS): [^\n']*'(\/[^']+)'/g,                                             // EPERM: operation not permitted, open '/tmp/x'
];
export function refusedPath(output: string, cwd: string): string | null {
  const mine = [cwd, real(cwd)];
  for (const re of REFUSED_PATH) {
    for (const m of output.matchAll(re)) {
      if (!mine.some((d) => inside(resolve(m[1]), d))) return m[1];
    }
  }
  return null;
}
// Can files be created in the temp folder the agent's commands get?
let tempWritable: boolean | undefined;
function tempIsWritable(): boolean {
  if (tempWritable === undefined) {
    try { rmSync(mkdtempSync(join(tmpdir(), "sprint-")), { recursive: true }); tempWritable = true; } catch { tempWritable = false; }
  }
  return tempWritable;
}

export function snapshot(cwd: string): string {
  const skip = new Set([".git", ".hg", ".venv", "venv", "node_modules", "target", "dist", "build", "vendor", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox"]);
  const dir = (d: string) => { try { return readdirSync(d, { withFileTypes: true }); } catch { return []; } };
  const top = dir(cwd).filter((e) => !skip.has(e.name)).sort((a, b) => a.name.localeCompare(b.name));
  const names = top.slice(0, 40).map((e) => (e.isDirectory() ? e.name + "/" : e.name));
  const kinds: [string, string][] = [
    ["pyproject.toml", "Python"], ["setup.py", "Python"], ["requirements.txt", "Python"], ["package.json", "JavaScript/TypeScript"],
    ["go.mod", "Go"], ["Cargo.toml", "Rust"], ["pom.xml", "Java (Maven)"], ["build.gradle", "Gradle"], ["build.gradle.kts", "Gradle"],
    ["Gemfile", "Ruby"], ["composer.json", "PHP"], ["Package.swift", "Swift"], ["CMakeLists.txt", "CMake"], ["Makefile", "Make"],
  ];
  const found = [...new Set(kinds.filter(([f]) => existsSync(join(cwd, f))).map(([, k]) => k))];
  const pkgs: string[] = [], tests: string[] = [];
  for (const base of ["", "src", "lib"]) {
    for (const e of dir(join(cwd, base))) {
      if (!e.isDirectory() || skip.has(e.name)) continue;
      const rel = base ? `${base}/${e.name}` : e.name;
      if (/^(?:tests?|__tests__|specs?)$/i.test(e.name)) tests.push(`${rel}/ (${dir(join(cwd, rel)).filter((f) => f.isFile() && isTestPath(`${rel}/${f.name}`)).length} files at its top level)`);
      else if (existsSync(join(cwd, rel, "__init__.py"))) pkgs.push(rel + "/");
    }
  }
  const lines = [`Top level: ${names.join("  ")}${top.length > 40 ? `  ... (${top.length - 40} more)` : ""}`];
  if (found.length) lines.push(`Project type: ${found.join(", ")}`);
  if (pkgs.length) lines.push(`Python packages: ${pkgs.join("  ")}`);
  if (tests.length) lines.push(`Tests: ${tests.join("  ")}`);
  for (const v of [".venv", "venv"]) {
    if (existsSync(join(cwd, v, "bin/python"))) { lines.push(`Python environment: ${v}/bin/python`); break; }
  }
  if (existsSync(join(cwd, "node_modules"))) lines.push("node_modules: installed");
  if (isDir(join(cwd, ".git"))) lines.push("Git repository: yes (use `git diff` to review your change)");
  return `[Project snapshot of ${cwd}]\n${lines.join("\n")}`;
}

// ---- the extension --------------------------------------------------------------------------------------------

const MARKS: [number, string][] = [
  [0.4, "Once your change works on your own check, stop and reply. Do not run broad test suites or add extra checks."],
  [0.6, "If your change works, reply now."],
  [0.8, "The time is almost over. Make sure your change is in place and reply now."],
];
const REVIEW = [
  "[Before you finish, check your work against the request.]",
  "1. Re-read the request. List every behaviour it asks for: each example, expected output and error message, and each",
  "   variant it names or implies (other call sites, sibling functions, other formats, sync and async versions, edge",
  "   cases such as empty input).",
  "2. Check each one now with a short script or test run, and look at the result.",
  "3. Run the existing tests of every module you changed: those test files only, not the whole suite.",
  "If something fails or was missed, fix it and check again. If everything passes, reply in one sentence.",
].join("\n");

export default function (pi: ExtensionAPI) {
  // Settings are read when pi loads the extension, so each session gets the environment it was started with.
  const asked = (process.env.SPRINT_POLICIES ?? DEFAULT_POLICIES).split(",").map((s) => s.trim()).filter(Boolean);
  const enabled = new Set(asked.includes("all") ? POLICIES : asked.filter((p) => POLICIES.includes(p)));
  const unknown = asked.filter((p) => p !== "all" && !POLICIES.includes(p));
  const TIMEOUT = num("SPRINT_BASH_TIMEOUT", 120), TRIM = num("SPRINT_TRIM_BYTES", 12000), SLEEP_MAX = num("SPRINT_SLEEP_MAX", 20);
  const CLOCK_MIN = num("SPRINT_CLOCK_MIN", 15), CLOCK_SET = process.env.SPRINT_CLOCK_MIN !== undefined;
  const PASSNOTE_MAX = num("SPRINT_PASSNOTE_MAX", 2), REVIEW_MAX = num("SPRINT_REVIEW_MAX", 1), DENIED_MAX = num("SPRINT_DENIED_MAX", 3);
  const SCAN = process.env.SPRINT_SCAN === "outside" ? "outside" : "roots";
  log("load", { policies: [...enabled], unknown });

  // Per task: the counters start again with each prompt of the user.
  let start = Date.now(), marksDone = 0, sourceEdits = 0, passNotes = 0, reviews = 0, deniedNotes = 0, lastTest = "";
  let snapshotDone = false;
  const minutes = () => (Date.now() - start) / 60000;
  function clockNote(): string | null {
    if (!enabled.has("clock")) return null;
    const used = minutes();
    let note: string | null = null;
    while (marksDone < MARKS.length && used >= MARKS[marksDone][0] * CLOCK_MIN) {
      note = `[Time check: ${Math.floor(used)} of ${CLOCK_MIN} minutes used. ${MARKS[marksDone][1]}]`;
      marksDone++;
    }
    if (note) log("clock", { minutes: Math.round(used * 10) / 10, mark: marksDone });
    return note;
  }

  pi.on("session_start", async (_event: any, ctx: any) => {
    if (!unknown.length || !ctx?.hasUI) return;
    try { ctx.ui.notify(`sprint: unknown policy ${unknown.join(", ")} (known: ${POLICIES.join(", ")})`, "warning"); } catch { /* no UI */ }
  });

  pi.on("before_agent_start", async (event: any, ctx: any) => {
    if (event.messageType !== "user") return;
    start = Date.now(); marksDone = 0; sourceEdits = 0; passNotes = 0; reviews = 0; deniedNotes = 0;
    if (!enabled.has("snapshot") || snapshotDone) return;
    snapshotDone = true;
    const text = snapshot(ctx.cwd);
    log("snapshot", { chars: text.length });
    return { message: { customType: "sprint-snapshot", content: text, display: false } };
  });

  pi.on("agent_before_settle", async (event: any) => {
    if (!enabled.has("review") || reviews >= REVIEW_MAX) return;
    const used = minutes();
    if (CLOCK_SET && used > 0.75 * CLOCK_MIN) return;
    reviews++;
    log("review", { n: reviews, minutes: Math.round(used * 10) / 10, edits: sourceEdits });
    return {
      entries: [...event.entries, { type: "custom_message", customType: "sprint-review", content: REVIEW, display: false }],
      continue: true,
    };
  });

  pi.on("tool_call", async (event: any, ctx: any) => {
    if (event.toolName === "edit" || event.toolName === "write") {
      if (isSourcePath(String(event.input?.path ?? ""))) sourceEdits++;
      return;
    }
    if (event.toolName !== "bash" || !event.input) return;
    const cmd = String(event.input.command ?? "");
    if (isTestCommand(cmd)) lastTest = cmd;
    if (enabled.has("suite") && broadPytest(cmd)) {
      log("block-suite");
      return { block: true, reason: `Whole-suite test runs are blocked here (they take most of the test time). ${narrow(cmd)}` };
    }
    if (enabled.has("slowtest") && backgroundTest(cmd)) {
      log("block-bgtest");
      return { block: true, reason: `Starting a test run in the background is blocked here: waiting for such runs takes minutes. ${narrow(cmd)}` };
    }
    if (enabled.has("slowtest") && longestSleep(cmd) > SLEEP_MAX) {
      log("block-sleep", { seconds: longestSleep(cmd) });
      return { block: true, reason: `Waiting more than ${SLEEP_MAX} seconds is blocked here. If you are waiting for a background run, stop it and do this instead. ${narrow(lastTest)}` };
    }
    if (enabled.has("noscan")) {
      const where = wideScan(cmd, ctx.cwd, SCAN);
      if (where) {
        log("block-scan");
        return { block: true, reason: `Searching ${where} is blocked here (such searches take minutes). Search the project directory (.) instead; installed dependencies are usually inside it (.venv, node_modules, vendor).` };
      }
    }
    if (enabled.has("noweb") && netCommand(cmd)) {
      log("block-web");
      return { block: true, reason: "Network access is blocked here. Work with the code in this directory and the dependencies already installed." };
    }
    if (enabled.has("timeout") && (event.input.timeout === undefined || event.input.timeout > TIMEOUT)) {
      log("timeout", { asked: event.input.timeout ?? null });
      event.input.timeout = TIMEOUT;
    }
  });

  pi.on("tool_result", async (event: any, ctx: any) => {
    let parts: any[] = event.content ?? [];
    let changed = false;
    const add = (note: string) => { parts = [...parts, { type: "text", text: `\n[${note}]` }]; changed = true; };
    const text = () => parts.filter((p: any) => p.type === "text").map((p: any) => p.text).join("");
    const bash = event.toolName === "bash";
    const cmd = bash ? String(event.input?.command ?? "") : "";

    if (enabled.has("trim") && bash && parts.every((p: any) => p.type === "text")) {
      const full = text();
      if (Buffer.byteLength(full) > TRIM) {
        const head = full.slice(0, Math.floor(TRIM / 3));
        const tail = full.slice(full.length - Math.floor((2 * TRIM) / 3));
        const cut = full.length - head.length - tail.length;
        log("trim", { chars: full.length, cut });
        parts = [{ type: "text", text: `${head}\n[... ${cut} characters cut by sprint; narrow the command (grep, head, tail, -q) to see them ...]\n${tail}` }];
        changed = true;
      }
    }
    if (enabled.has("slowtest") && bash) {
      const m = text().match(/timed out after (\d+) ?s(?:econds?)?\b/i);
      if (m) {
        const isTest = isTestCommand(cmd);
        log("timeout-note", { test: isTest });
        add(isTest
          ? `This test run was stopped at ${m[1]} seconds. Do not rerun it, and do not start it in the background. ${narrow(cmd)}`
          : `This command was stopped at ${m[1]} seconds; it may hang or loop. Do not rerun it unchanged: make it smaller or give it its own limit (\`timeout 20 ...\`).`);
      }
    }
    if (enabled.has("denied") && deniedNotes < DENIED_MAX && ["bash", "write", "edit", "read"].includes(event.toolName)) {
      const where = refusedPath(text(), ctx?.cwd ?? process.cwd());
      if (where) {
        deniedNotes++;
        log("denied-note", { n: deniedNotes, tool: event.toolName });
        add(`\`${where}\` is outside the project and the system refuses access to it here, so do not retry it. Put scratch files in the project directory${tempIsWritable() ? " (or under `$TMPDIR` in shell commands)" : ""} and delete them when you are done.`);
      }
    }
    if (enabled.has("passnote") && bash && sourceEdits > 0 && passNotes < PASSNOTE_MAX && isTestCommand(cmd) && testsPassed(text())) {
      passNotes++;
      log("passnote", { n: passNotes, edits: sourceEdits });
      add("These tests pass. If your own check of the change passes too, reply now. Do not add new tests or run wider suites.");
    }
    const note = clockNote();
    if (note) { parts = [...parts, { type: "text", text: `\n${note}` }]; changed = true; }
    if (changed) return { content: parts };
  });
}
