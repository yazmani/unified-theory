// Tests of sprint.ts against a stand-in for pi: no pi install, no model.   node --test sprint/pi-extension/
// Needs Node 22.18 or later (it loads the TypeScript file directly).
import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, readdirSync, realpathSync, statSync, writeFileSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import sprint, { commands, isSourcePath, isTestPath, snapshot, testsPassed, wideScan } from "./sprint.ts";

const project = realpathSync(mkdtempSync(join(tmpdir(), "sprint-test-")));
const KEYS = ["SPRINT_POLICIES", "SPRINT_SCAN", "SPRINT_CLOCK_MIN", "SPRINT_BASH_TIMEOUT", "SPRINT_TRIM_BYTES", "SPRINT_SLEEP_MAX",
  "SPRINT_PASSNOTE_MAX", "SPRINT_REVIEW_MAX", "SPRINT_DENIED_MAX", "SPRINT_LOG"];

// Load the extension with the given environment and return functions that play pi's events.
function load(env = {}) {
  for (const k of KEYS) delete process.env[k];
  Object.assign(process.env, env);
  const handlers = {};
  sprint({ on: (name, fn) => { handlers[name] = fn; } });
  const ctx = { cwd: project, hasUI: false };
  return {
    handlers, ctx,
    bash: async (command, timeout) => {
      const event = { toolName: "bash", input: { command, timeout } };
      return { verdict: await handlers.tool_call(event, ctx), input: event.input };
    },
    edit: (path) => handlers.tool_call({ toolName: "edit", input: { path } }, ctx),
    result: async (command, text, toolName = "bash") => {
      const r = await handlers.tool_result({ toolName, input: { command }, content: [{ type: "text", text }] }, ctx);
      return r ? r.content.map((p) => p.text).join("") : null;
    },
    prompt: () => handlers.before_agent_start({ messageType: "user", prompt: "fix it" }, ctx),
  };
}
const blocked = async (s, cmd) => (await s.bash(cmd)).verdict?.block === true;

test("defaults: time cap, no whole-disk search, network left alone", async () => {
  const s = load();
  assert.equal((await s.bash("ls")).input.timeout, 120);
  assert.equal((await s.bash("ls", 30)).input.timeout, 30);
  assert.equal((await s.bash("ls", 900)).input.timeout, 120);
  assert.equal(await blocked(s, "curl https://example.com"), false);
  assert.equal(await blocked(s, "sleep 100; tail log"), false);
});

test("settings come from the environment", async () => {
  const s = load({ SPRINT_BASH_TIMEOUT: "45", SPRINT_POLICIES: "timeout" });
  assert.equal((await s.bash("ls")).input.timeout, 45);
  assert.equal(await blocked(s, "find / -name x"), false);
  const none = load({ SPRINT_POLICIES: "" });
  assert.equal((await none.bash("ls")).input.timeout, undefined);
});

test("noscan: blocks searches of the disk, a home folder and parents of the project", async () => {
  const s = load();
  for (const cmd of ["find / -name '*.py'", "grep -rn foo ~", "rg foo $HOME", `grep -rn "foo bar" ${homedir()}`, "cd src && find /usr -name x",
    "sudo find / -name x", "locate setup.py", "mdfind -name foo", `find ${join(project, "..")} -name x`, 'bash -c "find / -name x"',
    "echo hi | xargs grep -r hi /"]) {
    assert.equal(await blocked(s, cmd), true, cmd);
  }
  for (const cmd of ["find . -name '*.py'", "grep -rn foo src/", 'grep -rn "/usr" .', "grep -n locate notes.py", "grep -rn foo . 2>/dev/null",
    "find src -name x > /dev/null", "find /no-such-folder-here -name x", `find ${project}/src -name x`, "grep -n foo /etc/hosts",
    "git grep -n mdfind", "grep -rn foo /tmp/elsewhere", "cat > a.sh <<'EOF'\nfind / -name x\nEOF", 'grep -rn -e "/" .', "grep -rn -A 3 /usr ."]) {
    assert.equal(await blocked(s, cmd), false, cmd);
  }
});

test("noscan: SPRINT_SCAN=outside blocks every search outside the project", async () => {
  // a folder three levels deep that exists here, e.g. /usr/share/man
  let deep = null;
  for (const base of ["/usr/share", "/usr/lib", "/usr/local"]) {
    try { const d = readdirSync(base).map((n) => join(base, n)).find((p) => statSync(p).isDirectory()); if (d) { deep = d; break; } } catch { /* next */ }
  }
  if (!deep) return;
  assert.equal(wideScan(`grep -rn foo ${deep}`, project), null);
  assert.equal(wideScan(`find ${deep} -name x`, join(deep, "some", "project")), deep, "a parent of the project");
  assert.equal(wideScan(`grep -rn foo ${deep}`, project, "outside"), deep);
  assert.equal(await blocked(load({ SPRINT_SCAN: "outside" }), `grep -rn foo ${deep}`), true);
  assert.equal(await blocked(load({ SPRINT_SCAN: "outside" }), "grep -rn foo src"), false);
});

test("noweb: opt-in, blocks commands that fetch, not commands that mention them", async () => {
  const s = load({ SPRINT_POLICIES: "noweb" });
  for (const cmd of ["curl -s https://example.com", "cd a && pip install x", "X=$(wget -qO- https://e.org)", ".venv/bin/python -m pip install y",
    "git -C a pull", 'bash -c "curl x"', "cat > a.py <<EOF\nx = 1\nEOF\ncurl https://example.com", "timeout 20 npm install", "uv pip install z", "go get example.com/m", "curl http://127.0.0.1:8000/x https://example.com/y"]) {
    assert.equal(await blocked(s, cmd), true, cmd);
  }
  for (const cmd of ["grep -n curl setup.py", "git status", 'echo "pip install x"', "cat docs/install.md", "git log --oneline | head", "npm test", ".venv/bin/python -m pytest tests/test_utils_curl.py -q",
    "sed -n '1,40p' pkg/utils/curl.py", "pip download --no-index --find-links=links -r req.txt", "curl -s http://127.0.0.1:8000/health", "curl localhost:3000/api",
    'pip download --index-url "file://$PWD/index" -r req.txt', "wget -qO- http://localhost:8080/ | head", "pip download --index-url=http://127.0.0.1:8901/ -r requirements.txt", "python - <<'EOF'\ncurl = 'curl https://x'\nEOF"]) {
    assert.equal(await blocked(s, cmd), false, cmd);
  }
});

test("trim: keeps the head and the tail of a long output", async () => {
  const s = load({ SPRINT_TRIM_BYTES: "300" });
  const out = await s.result("cat big", "HEAD" + "x".repeat(2000) + "TAIL");
  assert.ok(out.startsWith("HEAD") && out.endsWith("TAIL") && out.includes("characters cut"));
  assert.ok(out.length < 500);
  assert.equal(await s.result("cat small", "short"), null);
});

test("slowtest: no background test runs, no long sleeps, a hint after a timeout", async () => {
  const s = load({ SPRINT_POLICIES: "slowtest" });
  for (const cmd of ["pytest tests &", "nohup go test ./... > log 2>&1 &", "(npm test > out.txt 2>&1 &)", "sleep 100; tail log", "sleep 2m && cat log"]) {
    assert.equal(await blocked(s, cmd), true, cmd);
  }
  for (const cmd of ["pytest tests/test_a.py -x -q 2>&1 | tail -20", "sleep 5 && ls", "cargo test parse && echo ok", "python server.py &"]) {
    assert.equal(await blocked(s, cmd), false, cmd);
  }
  assert.match(await s.result(".venv/bin/python -m pytest tests", "...\nCommand timed out after 120 seconds"), /stopped at 120 seconds.*-k name/s);
  assert.match(await s.result("cargo test", "Command timed out after 120 seconds"), /cargo test name_of_test/);
  assert.match(await s.result("python loop.py", "Command timed out after 120 seconds"), /may hang or loop/);
  assert.equal(await s.result("pytest -q", "5 passed in 0.10s"), null);
  // the hint after a blocked sleep speaks of the runner used before
  await s.bash("go test ./pkg");
  assert.match((await s.bash("sleep 90")).verdict.reason, /-run TestName/);
});

test("denied: one line after a refused path outside the project, and only then", async () => {
  const s = load({ SPRINT_POLICIES: "denied", SPRINT_DENIED_MAX: "2" });
  assert.match(await s.result("cat > /tmp/repro.py <<EOF", "/bin/bash: /tmp/repro.py: Operation not permitted"), /`\/tmp\/repro\.py` is outside the project/);
  assert.match(await s.result("pytest", "PermissionError: [Errno 13] Permission denied: '/var/cache/x'"), /`\/var\/cache\/x`/);
  assert.equal(await s.result("touch /tmp/a", "touch: /tmp/a: Operation not permitted"), null, "at most SPRINT_DENIED_MAX notes");
  const t = load({ SPRINT_POLICIES: "denied" });
  for (const text of ["/bin/bash: ./run.sh: Permission denied", `${project}/run.sh: Permission denied`, "bash: run.sh: Permission denied",
    "Failed to establish a new connection: [Errno 1] Operation not permitted", "fatal: Unable to read current working directory: Operation not permitted",
    "5 passed in 0.10s"]) {
    assert.equal(await t.result("x", text), null, text);
  }
  assert.match(await t.result("x", ".venv/bin/python: can't open file '/opt/data/t.py': [Errno 1] Operation not permitted"), /`\/opt\/data\/t\.py`/);
  assert.match(await t.result("x", "/bin/bash: /out.txt: Read-only file system"), /`\/out\.txt`/);
  assert.match(await t.result(undefined, "EPERM: operation not permitted, open '/tmp/repro.py'", "write"), /`\/tmp\/repro\.py`/);
  assert.equal(await t.result(undefined, `EACCES: permission denied, open '${project}/locked.py'`, "write"), null);
  assert.equal(await load().result("x", "/bin/bash: /tmp/repro.py: Operation not permitted"), null, "off by default");
});

test("passnote: after a source edit, when a test run passes, for the common runners", async () => {
  const s = load({ SPRINT_POLICIES: "passnote", SPRINT_PASSNOTE_MAX: "10" });
  await s.prompt();
  assert.equal(await s.result("pytest tests/test_a.py", "5 passed in 0.10s"), null, "no edit yet");
  await s.edit("tests/test_a.py"); await s.edit("README.md");
  assert.equal(await s.result("pytest tests/test_a.py", "5 passed in 0.10s"), null, "test and prose edits do not count");
  await s.edit("src/pkg/a.go");
  for (const [cmd, out] of [["pytest tests/test_a.py", "5 passed, 1 warning in 0.10s"], ["go test ./pkg", "ok  \texample.com/pkg\t0.012s"],
    ["cargo test parse", "test result: ok. 3 passed; 0 failed; 0 ignored"], ["npx jest a.test.ts", "Tests:       2 passed, 2 total"],
    ["python -m unittest tests.test_a", "Ran 3 tests in 0.001s\n\nOK"], ["mvn -q test", "Tests run: 4, Failures: 0, Errors: 0, Skipped: 0"]]) {
    assert.match(await s.result(cmd, out), /These tests pass/, cmd);
  }
  for (const [cmd, out] of [["pytest tests/test_a.py", "1 failed, 4 passed in 0.10s"], ["pytest tests", "4 passed, 1 error in 0.2s"],
    ["go test ./pkg", "--- FAIL: TestA (0.00s)\nFAIL"], ["npx jest", "Tests:       1 failed, 2 passed, 3 total"],
    ["python -m unittest", "Ran 3 tests in 0.001s\n\nFAILED (failures=1)"], ["ls", "5 passed"], ["pytest -q", "no tests ran"]]) {
    assert.equal(await s.result(cmd, out), null, `${cmd}: ${out}`);
  }
  assert.equal(testsPassed("0 failed, 3 passed"), true);
});

test("clock: a time note once a mark is passed, counted from the prompt", async () => {
  const s = load({ SPRINT_POLICIES: "clock", SPRINT_CLOCK_MIN: "0.0001" });
  await s.prompt();
  await new Promise((r) => setTimeout(r, 15));
  assert.match(await s.result("ls", "a.py"), /Time check: 0 of 0\.0001 minutes used/);
  assert.equal(await s.result("ls", "a.py"), null, "each mark once");
  assert.equal(await load().result("ls", "a.py"), null, "off by default");
});

test("review: asks once per prompt", async () => {
  const s = load({ SPRINT_POLICIES: "review" });
  await s.prompt();
  const r = await s.handlers.agent_before_settle({ entries: [] });
  assert.equal(r.continue, true);
  assert.match(r.entries[0].content, /check your work against the request/);
  assert.equal(await s.handlers.agent_before_settle({ entries: [] }), undefined);
  await s.prompt();
  assert.equal((await s.handlers.agent_before_settle({ entries: [] })).continue, true);
});

test("unknown policy names are reported, the known ones still work", async () => {
  const s = load({ SPRINT_POLICIES: "timeout, nope" });
  assert.equal((await s.bash("ls")).input.timeout, 120);
  const seen = [];
  await s.handlers.session_start({ reason: "startup" }, { hasUI: true, ui: { notify: (m, level) => seen.push([m, level]) } });
  assert.equal(seen.length, 1);
  assert.match(seen[0][0], /unknown policy nope/);
  const all = load({ SPRINT_POLICIES: "all" });
  assert.equal(await blocked(all, "curl x"), true);
});

test("snapshot: describes the project without assuming its language", async () => {
  mkdirSync(join(project, "tests")); writeFileSync(join(project, "tests", "a.test.ts"), ""); writeFileSync(join(project, "package.json"), "{}");
  const text = snapshot(project);
  assert.match(text, /Project type: JavaScript\/TypeScript/);
  assert.match(text, /Tests: tests\/ \(1 files/);
  assert.doesNotMatch(text, /venv/);
  const s = load({ SPRINT_POLICIES: "snapshot" });
  assert.match((await s.prompt()).message.content, /Project snapshot/);
  assert.equal(await s.prompt(), undefined, "once per session");
});

test("helpers", () => {
  assert.deepEqual(commands("cd a && X=1 sudo find / -name 'a b' | head; echo $(curl u)").map((w) => w[0]), ["cd", "find", "head", "echo", "curl"]);
  assert.deepEqual(commands("timeout 30 .venv/bin/pytest -x")[0], ["pytest", "-x"]);
  assert.deepEqual(commands("cat <<EOF > a.txt\ncurl x\nEOF\nls -l").map((w) => w[0]), ["cat", "ls"]);
  assert.deepEqual(commands("wc -l <<<word\nls").map((w) => w[0]), ["wc", "ls"]);
  for (const p of ["tests/test_a.py", "pkg/a_test.go", "src/a.test.ts", "spec/models/user_spec.rb", "src/FooTest.java", "conftest.py", "a/__tests__/b.js"]) {
    assert.equal(isTestPath(p), true, p);
  }
  for (const p of ["src/a.py", "pkg/latest.go", "requests.py", "contest.py", "lib/attest/core.rs"]) assert.equal(isTestPath(p), false, p);
  assert.equal(isSourcePath("src/a.rs"), true);
  assert.equal(isSourcePath("docs/notes.md"), false);
});
