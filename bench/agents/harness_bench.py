#!/usr/bin/env python3
"""Run the same multi-turn coding session through different agent harnesses against one local server.

Harnesses: `claude` (Claude Code, Anthropic /v1/messages), `pi` (pi coding agent, OpenAI chat completions),
`opencode` (OpenCode, OpenAI chat completions). With BENCH_NO_NET=1 (the bug-fix suite) the claude and opencode
harnesses deny web tools and network commands. Cline has its own driver (cline_bench.py, over ACP).

Each turn is one non-interactive CLI call that continues the previous turn's session, with tools auto-approved.
Every run gets a fresh copy of a template repo and an isolated HOME / config dir, so the user's real settings and
the real project are never touched.

Raw transcripts may contain private project content: they go to --private-out (outside this repo). Only metrics
(no answer text, no file paths) go to --metrics-out.

  python3 -I bench/agents/harness_bench.py --harness pi --label NAME --base-url http://127.0.0.1:8091 --model MODEL_ID \
      --template DIR --private-out DIR --metrics-out results/agents/harness/harness-NAME.json [--context 131072] [--bin PATH]
"""
import argparse, ctypes, json, os, re, shutil, subprocess, sys, time, uuid, signal
from pathlib import Path

DEFAULT_TURNS = ["what are the changes about?", "allright lets commit this", "how can we improve this project?"]
TOOL_MARK = "\x00tool\x00"


def events(path: Path):
    for line in path.read_text(errors="replace").splitlines():
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            pass


# ---- per-harness setup, command line and output parsing -------------------------------------------------------

def setup_claude(a, home):
    cfg = home / ".claude"
    cfg.mkdir(parents=True)
    env = {"CLAUDE_CONFIG_DIR": str(cfg), "ANTHROPIC_BASE_URL": a.base_url, "ANTHROPIC_API_KEY": "local",
           "ANTHROPIC_MODEL": a.model, "ANTHROPIC_DEFAULT_HAIKU_MODEL": a.model, "ANTHROPIC_DEFAULT_SONNET_MODEL": a.model,
           "ANTHROPIC_DEFAULT_OPUS_MODEL": a.model, "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_TELEMETRY": "1",
           "CLAUDE_CODE_MAX_OUTPUT_TOKENS": str(a.max_tokens)}
    return env, {"session": str(uuid.uuid4())}


# Every command passes the prompt after "--": an issue text that starts with "--" (nox-1223: "--usage does not ...")
# was read as an unknown option, and the attempt ended in 0.4 s without the agent seeing it.
def cmd_claude(a, st, i, prompt):
    sess = ["--session-id", st["session"]] if i == 1 else ["--resume", st["session"]]
    deny = ["--settings", json.dumps({"permissions": {"deny": NO_NET}})] if os.environ.get("BENCH_NO_NET") else []
    # APPEND_SYSTEM: a file whose text is added to Claude Code's system prompt (pi's equivalent is PI_APPEND_SYSTEM)
    extra = ["--append-system-prompt", Path(os.environ["APPEND_SYSTEM"]).read_text()] if os.environ.get("APPEND_SYSTEM") else []
    return [a.bin or "claude", "-p", "--output-format", "stream-json", "--verbose",
            "--dangerously-skip-permissions", *deny, *extra, *sess, "--", prompt]


def parse_claude(path, st):
    chunks, tools, answer, usage = [], 0, "", {}
    for e in events(path):
        if e.get("type") == "assistant":
            for b in (e.get("message") or {}).get("content") or []:
                if b.get("type") == "text":
                    chunks.append(b.get("text", ""))
                elif b.get("type") == "tool_use":
                    tools += 1
                    chunks.append(TOOL_MARK)
        elif e.get("type") == "result":
            answer = e.get("result") or ""
            u = e.get("usage") or {}
            usage = {"prompt_tokens": u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
                     + u.get("cache_read_input_tokens", 0), "cached_tokens": u.get("cache_read_input_tokens", 0),
                     "stop": e.get("stop_reason") or e.get("subtype")}
    return chunks, tools, answer, usage


# claude-sub: Claude Code on the user's own subscription (Anthropic's servers, not a local one), as a frontier
# baseline. The login lives in the macOS keychain, which Claude Code finds only under the real HOME, so this harness
# keeps it; --safe-mode then drops the user's CLAUDE.md, memory, skills, plugins, MCP servers and hooks, and no
# session is saved. The web tools and network commands are denied, as pi's sprint extension does (a fetch of
# upstream code could leak the fix), and so is reading the user's folders, where the task cache holds the hidden
# tests. Bash could still reach them: check transcripts with sprint/frontier_audit.py.
NO_NET = ["WebFetch", "WebSearch", "Bash(curl:*)", "Bash(wget:*)", "Bash(pip install:*)", "Bash(pip3 install:*)",
          "Bash(uv pip install:*)", "Bash(uv add:*)", "Bash(git clone:*)", "Bash(git fetch:*)", "Bash(git pull:*)",
          "Bash(npm install:*)", "Bash(npm i:*)", "Read(~/Downloads/**)", "Read(~/.claude/**)", "Read(~/Documents/**)"]


NO_NET_SHELL = ["curl *", "wget *", "pip install *", "pip3 install *", "uv pip install *", "uv add *", "git clone *",
                "git fetch *", "git pull *", "npm install *", "npm i *"]


def setup_claude_sub(a, home):
    return {"HOME": str(Path.home()), "DISABLE_TELEMETRY": "1", "DISABLE_AUTOUPDATER": "1"}, {"session": str(uuid.uuid4())}


def cmd_claude_sub(a, st, i, prompt):
    sess = ["--session-id", st["session"]] if i == 1 else ["--resume", st["session"]]
    return [a.bin or "claude", "-p", "--model", a.model, "--output-format", "stream-json", "--verbose",
            "--dangerously-skip-permissions", "--safe-mode", "--no-session-persistence",
            "--settings", json.dumps({"permissions": {"deny": NO_NET}}), *sess, "--", prompt]


def setup_pi(a, home):
    agent = home / ".pi" / "agent"
    agent.mkdir(parents=True)
    (agent / "models.json").write_text(json.dumps({"providers": {"local": {
        "baseUrl": a.base_url.rstrip("/") + "/v1", "api": "openai-completions", "apiKey": "local",
        "models": [{"id": a.model, "contextWindow": a.context, "maxTokens": a.max_tokens}]}}}))
    settings = json.loads(os.environ.get("PI_SETTINGS") or "{}")   # pi settings as JSON, e.g. {"codemode": {"mode": "only"}}
    if os.environ.get("PI_EXTENSIONS"):   # colon-separated extension paths, e.g. sprint/pi-extension/sprint.ts
        settings["extensions"] = [str(Path(p).resolve()) for p in os.environ["PI_EXTENSIONS"].split(":") if p]
    if settings:
        (agent / "settings.json").write_text(json.dumps(settings))
    if os.environ.get("PI_APPEND_SYSTEM"):   # a file whose text pi adds to its system prompt
        shutil.copyfile(os.environ["PI_APPEND_SYSTEM"], agent / "APPEND_SYSTEM.md")
    return {"PI_CODING_AGENT_DIR": str(agent), "PI_OFFLINE": "1"}, {}


def cmd_pi(a, st, i, prompt):
    return [a.bin or "pi", "--mode", "json", "--offline", "--model", f"local/{a.model}",
            *(["--tools", os.environ["PI_TOOLS"]] if os.environ.get("PI_TOOLS") else []),   # e.g. +codemode
            *([] if i == 1 else ["--continue"]), *([] if pi_stdin(prompt) else ["--", prompt])]


# pi reads an argument that starts with "@" as a file to attach, even after "--" (shiki-1335: "@shikijs/stream: ...");
# such a prompt goes in on stdin, which pi takes as the message (trimmed).
def pi_stdin(prompt):
    return prompt.startswith("@")


def parse_pi(path, st):
    chunks, tools, usage = [], 0, {"prompt_tokens": 0, "cached_tokens": 0, "stop": None}
    for e in events(path):
        if e.get("type") != "message_end":
            continue
        m = e.get("message") or {}
        if m.get("role") != "assistant":
            continue
        for b in m.get("content") or []:
            if b.get("type") == "text":
                chunks.append(b.get("text", ""))
            elif b.get("type") == "toolCall":
                tools += 1
                chunks.append(TOOL_MARK)
        u = m.get("usage") or {}
        usage["prompt_tokens"] += u.get("input", 0) + u.get("cacheRead", 0)
        usage["cached_tokens"] += u.get("cacheRead", 0)
        usage["stop"] = m.get("stopReason")
    return chunks, tools, None, usage


# omp: oh-my-pi (github.com/can1357/oh-my-pi), a pi fork with its own tools (hashline edits, LSP, subagents). Same
# json events as pi. Its config lives under $HOME/.omp/agent, here the attempt's own HOME; JSON is valid YAML.
# --offline keeps its helper calls (judge, subagents) on the local server; the LLM-written title is off (one extra
# request per attempt). APPEND_SYSTEM is added to its system prompt as for Claude Code.
def setup_omp(a, home):
    agent = home / ".omp" / "agent"
    agent.mkdir(parents=True)
    (agent / "models.yml").write_text(json.dumps({"providers": {"local": {
        "baseUrl": a.base_url.rstrip("/") + "/v1", "api": "openai-completions", "apiKey": "local",
        "models": [{"id": a.model, "name": a.model, "contextWindow": a.context, "maxTokens": a.max_tokens}]}}}))
    (agent / "config.yml").write_text(json.dumps({"modelRoles": {"default": f"local/{a.model}"},
                                                  "update": {"auto": False}, "startup": {"quiet": True}}))
    return {"PI_CODING_AGENT_DIR": str(agent), "PI_NO_TITLE": "1", "PI_NOTIFICATIONS": "off",
            "OTEL_SDK_DISABLED": "true"}, {}


# omp sets its own reasoning effort (mostly high), which the proxy's effort policy leaves alone: OMP_THINKING
# (e.g. low) sets it with --thinking.
# The appended text goes in as text: omp reads a path relative to the attempt's folder, where the file is not, and
# then appends the path itself.
def cmd_omp(a, st, i, prompt):
    extra = ["--append-system-prompt", Path(os.environ["APPEND_SYSTEM"]).read_text()] if os.environ.get("APPEND_SYSTEM") else []
    if os.environ.get("OMP_THINKING"):
        extra += ["--thinking", os.environ["OMP_THINKING"]]
    if os.environ.get("OMP_TOOLS"):   # comma-separated tool names, e.g. read,bash,edit,glob,grep,write
        extra += ["--tools", os.environ["OMP_TOOLS"]]
    for p in (os.environ.get("OMP_EXTENSIONS") or "").split(":"):   # colon-separated extension files, as PI_EXTENSIONS
        if p:
            extra += ["-e", str(Path(p).resolve())]
    return [a.bin or "omp", "--mode", "json", "--offline", "--no-title", "--auto-approve", "--model", f"local/{a.model}",
            *extra, *([] if i == 1 else ["--continue"]), *([] if pi_stdin(prompt) else ["--", prompt])]


def setup_opencode(a, home):
    cfg = home / "opencode.json"
    # BENCH_NO_NET (bug-fix suite): no web tools and no network commands, as pi's sprint extension and the
    # claude harnesses do, since a fetch of upstream code could leak the fix
    nonet = {"tools": {"webfetch": False, "websearch": False},
             "permission": {"webfetch": "deny", "bash": {c: "deny" for c in NO_NET_SHELL}}} if os.environ.get("BENCH_NO_NET") else {}
    cfg.write_text(json.dumps({"$schema": "https://opencode.ai/config.json", "autoupdate": False, "share": "disabled", **nonet,
                               "model": f"local/{a.model}", "provider": {"local": {
                                   "npm": "@ai-sdk/openai-compatible", "name": "local",
                                   "options": {"baseURL": a.base_url.rstrip("/") + "/v1", "apiKey": "local"},
                                   "models": {a.model: {"name": a.model, "limit": {"context": a.context, "output": a.max_tokens}}}}}}))
    env = {"OPENCODE_CONFIG": str(cfg), "OPENCODE_DISABLE_AUTOUPDATE": "1", "XDG_CONFIG_HOME": str(home / ".config"),
           "XDG_DATA_HOME": str(home / ".local/share"), "XDG_CACHE_HOME": str(home / ".cache"),
           "XDG_STATE_HOME": str(home / ".local/state")}
    return env, {"session": None}


def cmd_opencode(a, st, i, prompt):
    sess = ["--session", st["session"]] if st.get("session") else []
    # --dir: opencode resolves the project from $PWD, not the process cwd (it once worked in the caller's repo).
    return [a.bin or "opencode", "run", "--format", "json", "--auto", "--dir", st["ws"], "-m", f"local/{a.model}", *sess, prompt]


def parse_opencode(path, st):
    chunks, tools, usage = [], 0, {"prompt_tokens": 0, "cached_tokens": 0, "stop": None}
    for e in events(path):
        st["session"] = st.get("session") or e.get("sessionID")
        p = e.get("part") or {}
        if e.get("type") == "text":
            chunks.append(p.get("text", ""))
        elif e.get("type") == "tool_use":
            tools += 1
            chunks.append(TOOL_MARK)
        elif e.get("type") == "step_finish":
            t = p.get("tokens") or {}
            usage["prompt_tokens"] += t.get("input", 0) + (t.get("cache") or {}).get("read", 0)
            usage["cached_tokens"] += (t.get("cache") or {}).get("read", 0)
            usage["stop"] = p.get("reason")
    return chunks, tools, None, usage


# dsh: DeepSeek Harness (github.com/deepseek-ai/deepseek-harness), headless profile. Its pi-ai adapter reaches the
# local server as a hand-declared OpenAI chat-completions route, so the sprint proxy's thinking policy applies as for
# pi. The patch overlay (applied after the shipped profile) points the default model at it, turns off the web tools
# and the LLM-written session title (one extra request per attempt), and appends APPEND_SYSTEM to the system prompt as
# Claude Code's --append-system-prompt does. dsh's own sandbox is off (danger-full-access): macOS refuses a sandbox
# inside BENCH_SANDBOX's, which already confines the attempt.
def setup_dsh(a, home):
    dsh_home = home / ".dsh"
    dsh_home.mkdir(parents=True)
    route = {"id": "llm-pi-ai-local", "name": "@deepseek-ai/dsh-llm-pi-ai/provider", "config": {
        "provider": "local", "displayName": "local", "apiKeyEnv": "LOCAL_API_KEY", "api": "openai-completions",
        "baseURL": a.base_url.rstrip("/") + "/v1",
        "models": [{"id": a.model, "name": a.model, "contextWindow": a.context, "maxTokens": a.max_tokens}]}}
    patch = [{"insert": [route]}, {"id": "agent-default-model", "config": {"provider": "local", "model": a.model}},
             *({"id": i, "disabled": True} for i in ("session-title-llm", "tool-web", "web-search-deepseek",
                                                      "web-deepseek-api", "web-fetch-http", "web"))]
    if os.environ.get("APPEND_SYSTEM"):
        patch.append({"id": "system-prompt", "config": {"personaSuffix": Path(os.environ["APPEND_SYSTEM"]).read_text()}})
    (dsh_home / "bench.patch.yml").write_text(json.dumps(patch, indent=1))   # JSON is valid YAML
    return {"DSH_HOME": str(dsh_home), "LOCAL_API_KEY": "local", "DSH_PERMISSION_MODE": "danger-full-access",
            "DSH_TELEMETRY_MODE": "DISABLED"}, {"patch": str(dsh_home / "bench.patch.yml"), "session": None}


def cmd_dsh(a, st, i, prompt):
    sess = ["--session-id", st["session"]] if st.get("session") else []
    return [a.bin or "dsh", "--profile", "headless", "--patch", st["patch"], "--json",
            "--permission-mode", "danger-full-access", "--approval-policy", "never", *sess, "--", prompt]


def parse_dsh(path, st):
    chunks, tools, answer, usage = [], 0, None, {"prompt_tokens": 0, "cached_tokens": 0, "stop": None}
    for e in events(path):   # --json events: session, status (turn/step start and end), thinking, text, tool_call,
        t = e.get("type")    # tool_result, final
        if t == "session":
            st["session"] = st.get("session") or e.get("sessionId")
        elif t == "text":
            chunks.append(e.get("text", ""))
        elif t == "tool_call":
            tools += 1
            chunks.append(TOOL_MARK)
        elif t == "status" and e.get("phase") == "step_end":
            usage["prompt_tokens"] += (e.get("usage") or {}).get("inputTokens", 0)
            usage["cached_tokens"] += (e.get("usage") or {}).get("cachedInputTokens", 0)
        elif t == "final":
            answer = e.get("text") or ""
            usage["stop"] = (e.get("reason") or {}).get("kind")
    return chunks, tools, answer, usage


HARNESSES = {"claude": (setup_claude, cmd_claude, parse_claude), "pi": (setup_pi, cmd_pi, parse_pi),
             "claude-sub": (setup_claude_sub, cmd_claude_sub, parse_claude),
             "opencode": (setup_opencode, cmd_opencode, parse_opencode), "dsh": (setup_dsh, cmd_dsh, parse_dsh),
             "omp": (setup_omp, cmd_omp, parse_pi)}


REPO = Path(__file__).resolve().parents[2]


def sandbox_runtimes() -> list:
    """The folders under the home folder (or this repository) that the attempt sandbox lets the agent read."""
    h = Path.home()
    return [h / ".local/bin", h / ".local/share/fnm", h / ".local/state/fnm_multishells", h / ".local/share/uv/python",
            h / ".local/share/claude", REPO / ".local/tools/harness", REPO / ".local/tools/dsh", REPO / "sprint/pi-extension"]


def sandbox_path(path: str, run: Path) -> str:
    """PATH without the folders the attempt sandbox cannot read: a tool found there fails with "Operation not
    permitted" instead of falling through to the system one (a wrapper `rm` on the launching shell's PATH broke every
    `rm` in two runs, 2026-12-16)."""
    real = lambda p: os.path.realpath(str(p))
    home, ok = real(Path.home()), [real(p) for p in (*sandbox_runtimes(), run)]
    inside = lambda p, root: p == root or p.startswith(root + os.sep)
    return os.pathsep.join(p for p in path.split(os.pathsep)
                           if p and (not inside(real(p), home) or any(inside(real(p), r) for r in ok)))


def seatbelt(run: Path, sys_tmp=None, read=()) -> str:
    """A macOS sandbox profile for one attempt (BENCH_SANDBOX=1, the bug-fix suite). The agent may read and write only
    its own attempt folder (its TMPDIR is moved there too) and write nowhere else, and read the runtimes it needs
    under the user's home (sandbox_runtimes: node, Python, the harness binaries, the sprint extension). Everything else under the home folder is unreadable (the task
    cache with the hidden tests, package caches holding newer releases of the projects under test, the user's own
    files), and so are /tmp and the system temp folder, where earlier attempts left upstream copies and fix scripts,
    and the other attempts' folders. A model searched the whole disk for a fixed upstream copy and found one in a package
    cache (2026-12-03), so blocking commands by pattern was not enough."""
    real = lambda p: os.path.realpath(str(p))
    home, run = real(Path.home()), real(run)
    tmp = " ".join(f'(subpath "{real(p)}")' for p in {"/tmp", "/var/tmp", sys_tmp or "/tmp"})
    sub = lambda *ps: " ".join(f'(subpath "{real(p)}")' for p in ps)
    runtimes = sub(*sandbox_runtimes())
    log = os.environ.get("SPRINT_LOG")
    return "\n".join([
        "(version 1)", "(allow default)",
        # no network but the local model server (and local sockets): a fetch of upstream code could leak the fix
        '(deny network-outbound)', '(allow network-outbound (remote ip "localhost:*") (remote unix-socket))',
        # no writes outside the attempt folder: /opt/homebrew and /Users/Shared hold the engines and tools
        '(deny file-write* (subpath "/"))', '(allow file-write* (subpath "/dev"))',
        f'(deny file-read-data file-write* (subpath "{home}") {tmp})',
        f"(allow file-read-data {runtimes})",
        *(f'(allow file-read-data (subpath "{real(p)}"))' for p in read),   # a Rust task's crates
        f'(allow file-read-data file-write* (subpath "{run}"))',
        # /usr/bin/git and other Xcode shims keep a lookup cache in the per-user temp folder, whatever TMPDIR says
        *([f'(allow file-read-data file-write* (regex #"^{re.escape(real(sys_tmp))}/xcrun_db"))'] if sys_tmp else []),
        *([f'(allow file-write* (literal "{real(log)}"))'] if log else []),
    ])


def kill_in_dir(root: Path) -> None:
    """Kill every process of ours whose working directory is inside root (one lsof call for all processes)."""
    out = subprocess.run(["lsof", "-a", "-d", "cwd", "-u", str(os.getuid()), "-Fpn"], capture_output=True, text=True).stdout
    prefix, pid = str(root.resolve()), None
    for line in out.splitlines():
        if line.startswith("p"):
            pid = int(line[1:])
        elif line.startswith("n") and pid and pid != os.getpid() and (line[1:] + "/").startswith(prefix + "/"):
            try:
                os.kill(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass


def copy_template(src: Path, dst: Path) -> None:
    """Copy a task template. On macOS, clone the whole tree in one call (APFS copy-on-write: no data written, about
    0.6 s instead of 5 s for an 835 MB template); fall back to a full copy elsewhere or across volumes."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "darwin":
        libc = ctypes.CDLL("libSystem.dylib", use_errno=True)
        if libc.clonefile(os.fsencode(src), os.fsencode(dst), ctypes.c_uint32(0x0001)) == 0:   # CLONE_NOFOLLOW
            return
    shutil.copytree(src, dst, symlinks=True)


def relocate_venv(ws: Path, template: Path) -> None:
    """Point a copied virtualenv at its new place. Its scripts' #! lines and pyvenv.cfg name the template's absolute
    path, which would tell the agent where the template lives (and what sits next to it)."""
    old, new = str(template.resolve()), str(ws.resolve())
    for venv in (ws / ".venv", ws / "venv"):
        if not (venv / "pyvenv.cfg").exists():
            continue
        # editable installs point at the source tree from site-packages (.pth files, __editable__ finders, direct_url)
        site = [f for sp in venv.glob("lib/python*/site-packages") for f in (*sp.iterdir(), *sp.glob("*/direct_url.json"))
                if f.suffix in (".pth", ".egg-link") or f.name.startswith("__editable__") or f.name == "direct_url.json"]
        for f in [venv / "pyvenv.cfg", *(venv / "bin").iterdir(), *site]:
            if f.is_file() and not f.is_symlink():
                try:
                    text = f.read_text()
                except (UnicodeDecodeError, OSError):
                    continue
                if old in text:
                    f.write_text(text.replace(old, new))


def agent_path(env: dict, ws: Path, cargo_home=None) -> None:
    """Give the agent the PATH of a developer's shell in the project. The virtualenv the bench itself runs in comes
    off it: with it there, a plain `python3` was the bench's Python, and under the sandbox it failed on that
    virtualenv's unreadable pyvenv.cfg. The project's own .venv, when it has one, goes first and becomes VIRTUAL_ENV,
    so plain `python` and `pytest` are the project's. A Go project gets the go command's settings for its own caches
    (bench/bugfix/common.py go_env), a Rust project cargo's, with its task's crates (rust_env), a TypeScript one CI mode for vitest or jest."""
    own = [env.get("VIRTUAL_ENV"), sys.prefix if sys.prefix != sys.base_prefix else None]
    drop = {os.path.realpath(os.path.join(v, "bin")) for v in own if v}
    parts = [p for p in env.get("PATH", "").split(os.pathsep) if p and os.path.realpath(p) not in drop]
    for k in ("VIRTUAL_ENV", "PYTHONHOME"):
        env.pop(k, None)
    for venv in (ws / ".venv", ws / "venv"):
        if (venv / "pyvenv.cfg").exists():
            parts.insert(0, str(venv / "bin"))
            env["VIRTUAL_ENV"] = str(venv)
            break
    env["PATH"] = os.pathsep.join(parts)
    sys.path.insert(0, str(REPO / "bench/bugfix"))
    if (ws / ".gomodcache").is_dir():   # a Go task: the module and build caches inside the project, no network
        from common import go_env
        env.update(go_env(ws))
    if (ws / "package.json").exists() and (ws / "node_modules").is_dir():   # a TypeScript task: run once, no watch mode
        from common import TS_ENV, jest_env, ts_runner
        env.update(TS_ENV)
        if ts_runner(ws) == "jest":
            env.update(jest_env(ws))
    if cargo_home and Path(cargo_home).is_dir():   # a Rust task: its crates beside the template, read-only, offline
        from common import rust_env
        env.update(rust_env(cargo_home))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--harness", required=True, choices=sorted(HARNESSES))
    ap.add_argument("--label", required=True)
    ap.add_argument("--base-url", required=True, help="server root, without /v1")
    ap.add_argument("--model", required=True)
    ap.add_argument("--template", required=True)
    ap.add_argument("--private-out", required=True)
    ap.add_argument("--metrics-out", required=True)
    ap.add_argument("--bin", default=None, help="harness executable (default: found on PATH)")
    ap.add_argument("--context", type=int, default=131072)
    ap.add_argument("--max-tokens", type=int, default=16384)
    ap.add_argument("--turns", default=None, help="JSON list of prompts (default: the 3-turn review/commit/improve session)")
    ap.add_argument("--timeout", type=int, default=1800, help="seconds per turn")
    a = ap.parse_args()
    turns = json.loads(Path(a.turns).read_text()) if a.turns else DEFAULT_TURNS
    setup, cmd, parse = HARNESSES[a.harness]

    run = Path(a.private_out) / a.label
    if run.exists():
        shutil.rmtree(run)
    ws, home = run / "ws", run / "home"
    copy_template(Path(a.template), ws)
    relocate_venv(ws, Path(a.template))
    home.mkdir(parents=True)
    extra, st = setup(a, home)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDECODE", "CLAUDE_CODE_", "ANTHROPIC_"))}
    env.update({"HOME": str(home), "PWD": str(ws), **extra})   # PWD too: some harnesses trust it over the real cwd
    cargo_home = Path(a.template).parent / "cargo-home"   # bench/bugfix/build.py make_rust_env
    agent_path(env, ws, cargo_home)
    st["ws"] = str(ws)
    if os.environ.get("BENCH_SANDBOX"):   # the sandbox shuts the system temp folders: give the agent its own
        env["PATH"] = sandbox_path(env["PATH"], run)
        (run / "tmp").mkdir()
        env["TMPDIR"] = env["CLAUDE_CODE_TMPDIR"] = str(run / "tmp")   # Claude Code ignores TMPDIR

    rows = []
    for i, prompt in enumerate(turns, 1):
        out = run / f"turn{i}.jsonl"
        t0 = time.perf_counter()
        with open(out, "w") as fo, open(run / f"turn{i}.stderr", "w") as fe:
            # Own process group: on timeout (and after the turn) kill everything the agent started too. Killing only
            # the harness left a model's runaway test scripts running for hours (one grew to 66 GB).
            argv = cmd(a, st, i, prompt)
            if os.environ.get("BENCH_SANDBOX"):
                read = [cargo_home] if cargo_home.is_dir() else []
                argv = ["/usr/bin/sandbox-exec", "-p", seatbelt(run, os.environ.get("TMPDIR"), read), *argv]
            fin = subprocess.DEVNULL
            if a.harness in ("pi", "omp") and pi_stdin(prompt):
                (run / f"turn{i}.prompt.md").write_text(prompt)
                fin = open(run / f"turn{i}.prompt.md")
            proc = subprocess.Popen(argv, cwd=ws, env=env, stdin=fin, stdout=fo, stderr=fe, start_new_session=True)
            if fin is not subprocess.DEVNULL:
                fin.close()
            try:
                rc = proc.wait(timeout=a.timeout)
            except subprocess.TimeoutExpired:
                rc = "timeout"
            finally:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
                kill_in_dir(run)   # tool commands a harness started in their own session escape killpg
        wall = time.perf_counter() - t0
        chunks, tools, answer, usage = parse(out, st)
        full = "".join(chunks)
        if answer is None:
            answer = full.rsplit(TOOL_MARK, 1)[-1].strip()
        full = full.replace(TOOL_MARK, "\n").strip()
        (run / f"turn{i}.answer.md").write_text(answer)
        (run / f"turn{i}.full.md").write_text(full)
        rows.append({"turn": i, "wall_s": round(wall, 1), "rc": rc, "stop": usage.get("stop"), "tool_calls": tools,
                     "answer_chars": len(answer), "prompt_tokens": usage.get("prompt_tokens"),
                     "cached_tokens": usage.get("cached_tokens")})
        print(f"{a.label} turn{i}: {wall:6.1f}s rc={rc} stop={usage.get('stop')} tools={tools} chars={len(answer)} "
              f"prompt={usage.get('prompt_tokens')} cached={usage.get('cached_tokens')}", flush=True)
        if rc == "timeout":
            break
    m = {"label": a.label, "harness": a.harness, "model": a.model, "base_url": a.base_url, "context": a.context,
         "when": time.strftime("%Y-%m-%d"), "turns": len(turns),
         "total_wall_s": round(sum(r["wall_s"] for r in rows), 1), "rows": rows}
    Path(a.metrics_out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.metrics_out).write_text(json.dumps(m, indent=1))
    print(f"== {a.label}: total {m['total_wall_s']}s; private transcripts in {run}")


if __name__ == "__main__":
    main()
