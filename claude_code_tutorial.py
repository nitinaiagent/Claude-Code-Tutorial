#!/usr/bin/env python3
"""
Claude Code: The Complete Tutorial — companion script
AI Agent Café · Nitin Monga

Everything here runs WITHOUT an API key, except `headless` and `sdk-demo`
(which need Claude Code installed / logged in, and `pip install claude-agent-sdk`).

Usage
-----
  python claude_code_tutorial.py simulate              # watch the agentic loop, step by step
  python claude_code_tutorial.py permissions           # try the allow/ask/deny rule engine
  python claude_code_tutorial.py context [path]        # estimate how much context a repo costs
  python claude_code_tutorial.py scaffold ./my-project # generate CLAUDE.md, .claude/, hooks, agents...
  python claude_code_tutorial.py lab --check ./expense-tracker   # self-grade the hands-on lab
  python claude_code_tutorial.py headless --prompt "..."         # call `claude -p` from Python
  python claude_code_tutorial.py sdk-demo --prompt "..."         # Claude Agent SDK example
  python claude_code_tutorial.py cheatsheet            # print the cheat sheet
  python claude_code_tutorial.py quiz                  # 10-question self test
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

# ---------------------------------------------------------------------------
# PART 1 · Context window accounting
# ---------------------------------------------------------------------------
# Real tokenizers differ, but ~4 characters per token is a good rule of thumb
# for English text and code. Use it to build intuition, not to bill anyone.

CHARS_PER_TOKEN = 4
CONTEXT_LIMIT = 200_000  # illustrative window size in tokens


def estimate_tokens(text: str) -> int:
    """Rough token estimate: ~4 characters per token."""
    return max(1, len(text) // CHARS_PER_TOKEN)


@dataclass
class ContextWindow:
    """Tracks what is in the model's context, by category, like /context does."""
    limit: int = CONTEXT_LIMIT
    parts: dict[str, int] = field(default_factory=dict)

    def add(self, category: str, text: str) -> int:
        n = estimate_tokens(text)
        self.parts[category] = self.parts.get(category, 0) + n
        return n

    @property
    def used(self) -> int:
        return sum(self.parts.values())

    def report(self) -> str:
        lines = [f"Context: {self.used:,} / {self.limit:,} tokens ({self.used / self.limit:.1%})"]
        width = 40
        for cat, n in sorted(self.parts.items(), key=lambda kv: -kv[1]):
            bar = "█" * max(1, round(width * n / self.limit))
            lines.append(f"  {cat:<22} {n:>8,}  {bar}")
        return "\n".join(lines)

    def compact(self, keep_ratio: float = 0.15) -> None:
        """What /compact does conceptually: history and tool results become a short summary."""
        squeezable = ("conversation", "tool results")
        removed = 0
        for cat in squeezable:
            if cat in self.parts:
                before = self.parts[cat]
                self.parts[cat] = int(before * keep_ratio)
                removed += before - self.parts[cat]
        print(f"  [compact] summarised history: freed ~{removed:,} tokens")


# ---------------------------------------------------------------------------
# PART 2 · Permission engine (deny > ask > allow, plus modes and hooks)
# ---------------------------------------------------------------------------

READ_ONLY_TOOLS = {"Read", "Glob", "Grep"}
EDIT_TOOLS = {"Edit", "Write"}


def _rule_matches(rule: str, tool: str, arg: str) -> bool:
    """Match rules like 'Bash(npm run test:*)', 'Edit(src/**)', 'Read(./.env)', 'mcp__github__*', 'WebFetch'."""
    m = re.fullmatch(r"([\w*]+)(?:\((.*)\))?", rule)
    if not m:
        return False
    r_tool, r_arg = m.group(1), m.group(2)
    if not fnmatch.fnmatch(tool, r_tool):
        return False
    if r_arg is None:  # bare tool name matches every use
        return True
    if r_arg.endswith(":*"):  # Bash prefix rule
        return arg.startswith(r_arg[:-2])
    if r_arg.startswith("domain:"):
        return r_arg[len("domain:"):] in arg
    norm = arg[2:] if arg.startswith("./") else arg
    pat = r_arg[2:] if r_arg.startswith("./") else r_arg
    return fnmatch.fnmatch(norm, pat) or norm == pat


@dataclass
class PermissionEngine:
    allow: list[str] = field(default_factory=list)
    ask: list[str] = field(default_factory=list)
    deny: list[str] = field(default_factory=list)
    mode: str = "default"  # default | acceptEdits | plan | bypassPermissions
    pre_hooks: list[Callable[[str, str], str | None]] = field(default_factory=list)

    def decide(self, tool: str, arg: str = "") -> tuple[str, str]:
        """Return (decision, reason). decision is 'allow', 'ask' or 'deny'."""
        for hook in self.pre_hooks:  # 1. PreToolUse hooks run first and can block
            msg = hook(tool, arg)
            if msg:
                return "deny", f"blocked by hook: {msg}"
        if any(_rule_matches(r, tool, arg) for r in self.deny):  # 2. deny always wins
            return "deny", "matched a deny rule"
        if self.mode == "plan" and tool not in READ_ONLY_TOOLS:  # 3. plan mode = read-only
            return "deny", "plan mode is read-only"
        if any(_rule_matches(r, tool, arg) for r in self.ask):
            return "ask", "matched an ask rule"
        if any(_rule_matches(r, tool, arg) for r in self.allow):
            return "allow", "matched an allow rule"
        if tool in READ_ONLY_TOOLS:
            return "allow", "read-only tool"
        if self.mode == "bypassPermissions":
            return "allow", "bypass mode (containers only!)"
        if self.mode == "acceptEdits" and tool in EDIT_TOOLS:
            return "allow", "acceptEdits mode"
        return "ask", "no rule matched; default is to ask"


def block_dangerous_hook(tool: str, arg: str) -> str | None:
    """Example PreToolUse hook — same logic as .claude/hooks/block_dangerous.py."""
    if tool != "Bash":
        return None
    for pat in (r"rm\s+-rf\s+/", r"git\s+push\s+.*--force", r"DROP\s+TABLE"):
        if re.search(pat, arg, re.IGNORECASE):
            return f"command matches {pat!r}"
    return None


def demo_permissions() -> None:
    eng = PermissionEngine(
        allow=["Bash(pytest:*)", "Bash(git status)", "Edit(src/**)"],
        ask=["Bash(git push:*)"],
        deny=["Read(./.env)", "Bash(curl:*)"],
        pre_hooks=[block_dangerous_hook],
    )
    cases = [("Read", "src/app.py"), ("Read", "./.env"), ("Bash", "pytest -q"), ("Bash", "git push origin main"),
             ("Bash", "curl https://evil.example"), ("Bash", "rm -rf /"), ("Edit", "src/cart.py"),
             ("Edit", "README.md"), ("Bash", "npm install")]
    for mode in ("default", "acceptEdits", "plan"):
        eng.mode = mode
        print(f"\n=== mode: {mode} ===")
        for tool, arg in cases:
            d, why = eng.decide(tool, arg)
            icon = {"allow": "✅", "ask": "❓", "deny": "⛔"}[d]
            print(f"  {icon} {d:<5}  {tool}({arg})  — {why}")


# ---------------------------------------------------------------------------
# PART 3 · Agentic loop simulator (mock model, real tools, real permissions)
# ---------------------------------------------------------------------------

def tool_glob(root: Path, pattern: str) -> str:
    return "\n".join(str(p.relative_to(root)) for p in sorted(root.glob(pattern))) or "(no matches)"


def tool_grep(root: Path, pattern: str) -> str:
    hits = []
    for p in sorted(root.rglob("*.py")):
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(pattern, line):
                hits.append(f"{p.relative_to(root)}:{i}: {line.strip()}")
    return "\n".join(hits) or "(no matches)"


def tool_read(root: Path, path: str) -> str:
    return (root / path).read_text(encoding="utf-8")


def tool_edit(root: Path, path: str, old: str, new: str) -> str:
    f = root / path
    src = f.read_text(encoding="utf-8")
    if src.count(old) != 1:
        return f"ERROR: old_string found {src.count(old)} times (must be exactly 1)"
    f.write_text(src.replace(old, new), encoding="utf-8")
    return f"Edited {path}"


def tool_bash(root: Path, command: str) -> str:
    r = subprocess.run(command, shell=True, cwd=root, capture_output=True, text=True, timeout=60)
    return (r.stdout + r.stderr).strip() or f"(exit {r.returncode})"


class ScriptedModel:
    """Stands in for Claude. A real model *decides* each step from the context;
    here the decisions are scripted so you can watch the mechanics offline."""

    def __init__(self):
        self.script = [
            ("Let me find the Python files first.", [("Glob", {"pattern": "**/*.py"})]),
            ("I'll search for the discount logic and the TODO.", [("Grep", {"pattern": r"TODO|def apply"})]),
            ("Reading the file to understand it.", [("Read", {"path": "shop/discount.py"})]),
            ("Bug: using float math for money. Fixing it with Decimal.",
             [("Edit", {"path": "shop/discount.py",
                        "old": "return round(price * (1 - pct / 100), 2)  # TODO: float bug",
                        "new": "q = Decimal(str(price)) * (1 - Decimal(pct) / 100)\n"
                               "    return q.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)"}),
              ("Edit", {"path": "shop/discount.py", "old": "def apply",
                        "new": "from decimal import Decimal, ROUND_HALF_UP\n\n\ndef apply"})]),
            ("Now verifying with the test.", [("Bash", {"command": f'"{sys.executable}" -m shop.test_discount'})]),
            ("Done. Replaced float rounding with Decimal (ROUND_HALF_UP); the test passes.", []),
        ]
        self.step = 0

    def create(self, messages: list[dict]) -> dict:
        text, calls = self.script[min(self.step, len(self.script) - 1)]
        self.step += 1
        return {"text": text, "tool_calls": [{"name": n, "input": i} for n, i in calls]}


def make_demo_repo() -> Path:
    root = Path(tempfile.mkdtemp(prefix="cc_demo_"))
    (root / "shop").mkdir()
    (root / "shop" / "__init__.py").write_text("", encoding="utf-8")
    (root / "shop" / "discount.py").write_text(textwrap.dedent('''\
        def apply_discount(price, pct):
            """Return price after a percentage discount."""
            return round(price * (1 - pct / 100), 2)  # TODO: float bug
        '''), encoding="utf-8")
    (root / "shop" / "test_discount.py").write_text(textwrap.dedent('''\
        from decimal import Decimal
        from shop.discount import apply_discount
        assert str(apply_discount(2.675, 0)) == "2.68", apply_discount(2.675, 0)
        assert apply_discount(19.99, 15) == Decimal("16.99")
        print("ALL TESTS PASSED")
        '''), encoding="utf-8")
    (root / "CLAUDE.md").write_text("# Demo shop\n- Money must use Decimal, never float.\n- Test: python -m shop.test_discount\n", encoding="utf-8")
    return root


def run_agent_loop(task: str, auto_approve: bool = True, verbose: bool = True) -> str:
    root = make_demo_repo()
    tools = {"Glob": lambda a: tool_glob(root, a["pattern"]), "Grep": lambda a: tool_grep(root, a["pattern"]),
             "Read": lambda a: tool_read(root, a["path"]),
             "Edit": lambda a: tool_edit(root, a["path"], a["old"], a["new"]),
             "Bash": lambda a: tool_bash(root, a["command"])}
    perms = PermissionEngine(allow=["Bash(*test_discount*)"], pre_hooks=[block_dangerous_hook])
    ctx = ContextWindow()
    ctx.add("system + tools", "x" * 12_000)                       # system prompt and tool schemas
    ctx.add("CLAUDE.md", (root / "CLAUDE.md").read_text(encoding="utf-8"))
    ctx.add("conversation", task)
    model, messages = ScriptedModel(), [{"role": "user", "content": task}]
    say = print if verbose else (lambda *a, **k: None)
    say(f"📁 demo repo: {root}\n👤 USER: {task}\n")

    for turn in range(1, 20):
        reply = model.create(messages)                            # 1 API call per iteration
        say(f"── iteration {turn} ─ model call ({ctx.used:,} tokens sent) ──")
        say(f"🤖 {reply['text']}")
        ctx.add("conversation", reply["text"])
        messages.append({"role": "assistant", "content": reply})
        if not reply["tool_calls"]:                               # no tool_use -> turn ends
            say("\n✅ No tool call requested → loop ends.\n")
            say(ctx.report())
            shutil.rmtree(root, ignore_errors=True)
            return reply["text"]
        results = []
        for call in reply["tool_calls"]:
            arg = next(iter(call["input"].values()))
            decision, why = perms.decide(call["name"], str(arg))
            label = f"{call['name']}({str(arg)[:50]})"
            if decision == "deny" or (decision == "ask" and not auto_approve):
                out = f"Permission denied: {why}"
            else:
                if decision == "ask":
                    say(f"   ❓ would ask you: {label}  → (auto-approved in demo)")
                out = tools[call["name"]](call["input"])
            n = ctx.add("tool results", out)
            say(f"   🔧 {label}  [{decision}: {why}]  → {n} tokens")
            for line in out.splitlines()[:4]:
                say(f"      │ {line}")
            results.append({"type": "tool_result", "content": out})
        messages.append({"role": "user", "content": results})
    return "max turns reached"


# ---------------------------------------------------------------------------
# PART 4 · Project scaffolder: every config file from the tutorial
# ---------------------------------------------------------------------------

SCAFFOLD: dict[str, str] = {
    "CLAUDE.md": """\
        # {name}

        ## Commands
        - Tests: `pytest -q`   (single: `pytest tests/test_x.py::test_y -q`)
        - Lint/format: `ruff check . --fix && ruff format .`

        ## Architecture
        - Source in `src/`, tests in `tests/`.

        ## Rules
        - IMPORTANT: every new feature needs a test.
        - Money is always `Decimal`, never float.
        - Don't edit generated files in `migrations/` by hand.
        """,
    ".claude/settings.json": json.dumps({
        "permissions": {
            "allow": ["Bash(pytest:*)", "Bash(ruff:*)", "Bash(git status)", "Bash(git diff:*)", "Bash(git log:*)"],
            "ask": ["Bash(git push:*)"],
            "deny": ["Read(./.env)", "Read(./secrets/**)", "Bash(rm -rf:*)", "Bash(curl:*)"],
        },
        "hooks": {
            "PostToolUse": [{"matcher": "Edit|Write",
                             "hooks": [{"type": "command", "command": "ruff format . --quiet"}]}],
            "PreToolUse": [{"matcher": "Bash",
                            "hooks": [{"type": "command", "command": "python .claude/hooks/block_dangerous.py"}]}],
        },
    }, indent=2) + "\n",
    ".claude/settings.local.json": json.dumps({"permissions": {"allow": []}}, indent=2) + "\n",
    ".claude/hooks/block_dangerous.py": """\
        import json, re, sys

        payload = json.load(sys.stdin)
        cmd = payload.get("tool_input", {}).get("command", "")
        BLOCK = [r"rm\\s+-rf\\s+/", r"git\\s+push\\s+.*--force", r"DROP\\s+TABLE", r"\\.env\\b"]
        for pat in BLOCK:
            if re.search(pat, cmd, re.IGNORECASE):
                print(f"Blocked by policy: matches {pat!r}. Find a safer approach.", file=sys.stderr)
                sys.exit(2)
        sys.exit(0)
        """,
    ".claude/agents/code-reviewer.md": """\
        ---
        name: code-reviewer
        description: Expert reviewer. Use PROACTIVELY after code changes to check correctness, security and tests.
        tools: Read, Grep, Glob, Bash
        model: opus
        ---
        You are a senior reviewer. Run `git diff` to see recent changes, then check correctness,
        edge cases, security (injection, secrets, authz) and test coverage.
        Report as CRITICAL / WARNING / SUGGESTION with file:line. Never edit files.
        """,
    ".claude/agents/test-runner.md": """\
        ---
        name: test-runner
        description: Runs the test suite and triages failures. Use when tests need running or are failing.
        tools: Bash, Read, Grep
        model: haiku
        ---
        Run `pytest -q`. For each failure report: test name, the assertion, the most likely cause
        (file:line). Keep the report under 20 lines.
        """,
    ".claude/commands/fix-issue.md": """\
        ---
        description: Fix a GitHub issue end to end
        allowed-tools: Bash(gh issue view:*), Bash(pytest:*), Edit, Read, Grep
        ---
        Fix GitHub issue #$ARGUMENTS.
        1. `gh issue view $ARGUMENTS` to read it.
        2. Write a failing test that reproduces it.
        3. Fix the code until it passes; run the full suite.
        4. Summarise the root cause in 3 lines.
        """,
    ".claude/skills/release-notes/SKILL.md": """\
        ---
        name: release-notes
        description: Write release notes from git history. Use when asked for a changelog or release notes.
        ---
        1. Run `git log --oneline $(git describe --tags --abbrev=0)..HEAD`.
        2. Group commits into Features / Fixes / Breaking changes.
        3. One line per item, user-facing language.
        """,
    ".mcp.json": json.dumps({"mcpServers": {"postgres": {
        "command": "npx", "args": ["-y", "@modelcontextprotocol/server-postgres", "${DATABASE_URL}"]}}}, indent=2) + "\n",
    ".github/workflows/claude-review.yml": """\
        name: Claude PR review
        on:
          pull_request:
            types: [opened, synchronize]
        jobs:
          review:
            runs-on: ubuntu-latest
            permissions: { contents: read, pull-requests: write }
            steps:
              - uses: actions/checkout@v4
              - uses: anthropics/claude-code-action@v1
                with:
                  anthropic_api_key: ${{ secrets.ANTHROPIC_API_KEY }}
                  prompt: |
                    Review this PR for bugs, security and missing tests. Follow CLAUDE.md.
                  claude_args: "--max-turns 8"
        """,
}


def scaffold(target: Path, force: bool = False) -> None:
    target.mkdir(parents=True, exist_ok=True)
    for rel, body in SCAFFOLD.items():
        p = target / rel
        if p.exists() and not force:
            print(f"  skip (exists)  {rel}")
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(textwrap.dedent(body).replace("{name}", target.resolve().name), encoding="utf-8")
        print(f"  wrote          {rel}")
    gi = target / ".gitignore"
    lines = gi.read_text(encoding="utf-8").splitlines() if gi.exists() else []
    if ".claude/settings.local.json" not in lines:
        gi.write_text("\n".join(lines + [".claude/settings.local.json", "CLAUDE.local.md", ".env"]) + "\n", encoding="utf-8")
        print("  updated        .gitignore")


# ---------------------------------------------------------------------------
# PART 5 · Lab checker (Section 10 of the PDF)
# ---------------------------------------------------------------------------

def lab_check(root: Path) -> int:
    def exists(p): return (root / p).exists()
    def contains(p, s): return exists(p) and s.lower() in (root / p).read_text(encoding="utf-8", errors="ignore").lower()
    settings = {}
    if exists(".claude/settings.json"):
        try:
            settings = json.loads((root / ".claude/settings.json").read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    checks = [
        ("Step 1  git repo initialised", exists(".git")),
        ("Step 4  package expense_tracker/ with cli.py", exists("expense_tracker/cli.py")),
        ("Step 4  tests/ folder exists", exists("tests")),
        ("Step 5  CLAUDE.md exists", exists("CLAUDE.md")),
        ("Step 5  CLAUDE.md mentions Decimal", contains("CLAUDE.md", "decimal")),
        ("Step 6  export/CSV feature present", any("csv" in p.read_text(encoding="utf-8", errors="ignore").lower()
                                                 for p in (root / "expense_tracker").glob("*.py")) if exists("expense_tracker") else False),
        ("Step 7  permission rules in .claude/settings.json", bool(settings.get("permissions"))),
        ("Step 7  .env is denied", any(".env" in r for r in settings.get("permissions", {}).get("deny", []))),
        ("Step 8  PostToolUse hook configured", "PostToolUse" in settings.get("hooks", {})),
        ("Step 9  custom slash command", any((root / ".claude/commands").glob("*.md")) if exists(".claude/commands") else False),
        ("Step 10 reviewer subagent", any((root / ".claude/agents").glob("*.md")) if exists(".claude/agents") else False),
        ("Step 12 COMMANDS.md generated headlessly", exists("COMMANDS.md")),
    ]
    if exists("tests"):
        r = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=root, capture_output=True, text=True)
        checks.append(("Tests pass (pytest -q)", r.returncode == 0))
    score = sum(ok for _, ok in checks)
    for name, ok in checks:
        print(f"  {'✅' if ok else '⬜'} {name}")
    print(f"\nScore: {score}/{len(checks)}" + ("  🎉 lab complete!" if score == len(checks) else ""))
    return 0 if score == len(checks) else 1


# ---------------------------------------------------------------------------
# PART 6 · Headless mode and the Agent SDK
# ---------------------------------------------------------------------------

def headless(prompt: str, allowed_tools: str | None = None, max_turns: int = 5, cwd: str = ".") -> dict:
    """Run `claude -p` and return the parsed JSON result (same as CI usage)."""
    exe = shutil.which("claude")
    if not exe:
        raise SystemExit("Claude Code CLI not found. Install: https://docs.claude.com/en/docs/claude-code")
    cmd = [exe, "-p", prompt, "--output-format", "json", "--max-turns", str(max_turns)]
    if allowed_tools:
        cmd += ["--allowedTools", allowed_tools]
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=600)
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        return {"raw": r.stdout, "stderr": r.stderr, "returncode": r.returncode}


async def sdk_demo(prompt: str, cwd: str = ".") -> None:
    """Minimal Claude Agent SDK agent: read-only codebase Q&A."""
    try:
        from claude_agent_sdk import ClaudeAgentOptions, query
    except ImportError:
        raise SystemExit("pip install claude-agent-sdk   (also needs Claude Code installed and logged in)")
    options = ClaudeAgentOptions(
        cwd=cwd,
        allowed_tools=["Read", "Grep", "Glob"],
        permission_mode="default",
        system_prompt="You answer questions about this codebase. Never modify files. Be concise.",
        max_turns=10,
    )
    async for message in query(prompt=prompt, options=options):
        kind = type(message).__name__
        if kind == "AssistantMessage":
            for block in message.content:
                if hasattr(block, "text"):
                    print("🤖", block.text)
                elif hasattr(block, "name"):
                    print(f"   🔧 {block.name}({json.dumps(getattr(block, 'input', {}))[:80]})")
        elif kind == "ResultMessage":
            cost = getattr(message, "total_cost_usd", None)
            print(f"\n✅ done in {getattr(message, 'num_turns', '?')} turns" + (f", ${cost:.4f}" if cost else ""))


# ---------------------------------------------------------------------------
# PART 7 · Cheat sheet and quiz
# ---------------------------------------------------------------------------

CHEATSHEET = """
CLAUDE CODE CHEAT SHEET ─ AI Agent Café
─────────────────────────────────────────────────────────────────────
LAUNCH       claude | claude "task" | claude -p "task" (headless)
             claude -c (continue) | claude -r (resume) | claude doctor
FLAGS        --model opus|sonnet|haiku  --permission-mode plan
             --allowedTools "Bash(npm:*)"  --output-format json  --max-turns N
KEYS         Esc stop · Esc Esc rewind · Shift+Tab modes · @file · !cmd · /
SESSION      /init /clear /compact [focus] /context /cost /usage /model
             /rewind /resume /memory /permissions /config /status /help
EXTEND       /agents /hooks /mcp /plugin /review /security-review
             /install-github-app
FILES        CLAUDE.md · ~/.claude/CLAUDE.md · .claude/settings.json
             .claude/settings.local.json · .claude/commands/*.md
             .claude/agents/*.md · .claude/skills/<n>/SKILL.md · .mcp.json
RULES        Bash(npm test)  Bash(npm run test:*)  Edit(src/**)
             Read(./.env)  WebFetch(domain:x.com)  mcp__github__*
             precedence: deny > ask > allow
MODES        default · acceptEdits · plan · bypassPermissions (containers only)
HOOKS        PreToolUse PostToolUse UserPromptSubmit Stop SubagentStop
             Notification SessionStart SessionEnd PreCompact · exit 2 = block
MCP          claude mcp add NAME -- cmd args
             claude mcp add --transport http NAME URL · --scope project
SDK          pip install claude-agent-sdk · query(prompt, ClaudeAgentOptions(...))
WORKFLOW     Explore → Plan → Code → Verify → Commit
GOLDEN       verify with tests · /clear between tasks · short CLAUDE.md
             hooks for musts · subagents for noise · review every diff
"""

QUIZ = [
    ("Where does Claude Code execute a Bash command?", ["On Anthropic's servers", "On your machine, via the harness"], 1),
    ("What ends one agentic-loop turn?", ["A reply with no tool_use", "A fixed 3 iterations"], 0),
    ("Which file is loaded into every session automatically?", ["README.md", "CLAUDE.md"], 1),
    ("Precedence of permission rules?", ["allow > ask > deny", "deny > ask > allow"], 1),
    ("Plan mode allows…", ["Reading and research only", "Edits without asking"], 0),
    ("Best tool to ALWAYS run a formatter after edits?", ["A line in CLAUDE.md", "A PostToolUse hook"], 1),
    ("Why use a subagent for a big codebase search?", ["Its noise stays out of the main context", "It is always cheaper per token"], 0),
    ("Exit code that makes a hook block an action?", ["1", "2"], 1),
    ("Command to run Claude Code non-interactively in CI?", ["claude -p", "claude --ci"], 0),
    ("Only safe place for bypassPermissions mode?", ["Your laptop", "A disposable, isolated container"], 1),
]


def quiz() -> None:
    score = 0
    for i, (q, opts, ans) in enumerate(QUIZ, 1):
        print(f"\nQ{i}. {q}")
        for j, o in enumerate(opts):
            print(f"   {j + 1}) {o}")
        try:
            pick = int(input("   your answer: ").strip()) - 1
        except (ValueError, EOFError):
            pick = -1
        ok = pick == ans
        score += ok
        print("   ✅ correct" if ok else f"   ❌ answer: {opts[ans]}")
    print(f"\nScore: {score}/{len(QUIZ)}")


def context_report(path: Path) -> None:
    ctx = ContextWindow()
    exts = {".py", ".js", ".ts", ".tsx", ".md", ".json", ".yml", ".yaml", ".toml", ".sql", ".go", ".java", ".rs"}
    skip = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build"}
    files = [p for p in path.rglob("*") if p.is_file() and p.suffix in exts and not (set(p.parts) & skip)]
    sizes = sorted(((estimate_tokens(p.read_text(encoding="utf-8", errors="ignore")), p) for p in files), reverse=True)
    total = sum(n for n, _ in sizes)
    print(f"{len(files)} source files ≈ {total:,} tokens ({total / CONTEXT_LIMIT:.0%} of a {CONTEXT_LIMIT:,}-token window)\n")
    print("Largest files (what a careless 'read everything' would cost):")
    for n, p in sizes[:10]:
        print(f"  {n:>8,}  {p.relative_to(path)}")
    if (path / "CLAUDE.md").exists():
        n = ctx.add("CLAUDE.md", (path / "CLAUDE.md").read_text(encoding="utf-8"))
        print(f"\nCLAUDE.md costs ~{n:,} tokens on EVERY turn" + ("  ⚠ consider trimming" if n > 2500 else "  ✓ lean"))
    print("\nTip: Claude reads files on demand with Grep/Glob/Read, so it rarely needs all of this.")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Claude Code tutorial companion (AI Agent Café)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("simulate", help="watch the agentic loop offline")
    sub.add_parser("permissions", help="try the permission engine")
    c = sub.add_parser("context", help="estimate repo context cost"); c.add_argument("path", nargs="?", default=".")
    s = sub.add_parser("scaffold", help="generate .claude/ config"); s.add_argument("target"); s.add_argument("--force", action="store_true")
    l = sub.add_parser("lab", help="hands-on lab helper"); l.add_argument("--check", metavar="DIR", required=True)
    h = sub.add_parser("headless", help="run claude -p"); h.add_argument("--prompt", required=True)
    h.add_argument("--allowed-tools"); h.add_argument("--max-turns", type=int, default=5)
    d = sub.add_parser("sdk-demo", help="Agent SDK example"); d.add_argument("--prompt", required=True); d.add_argument("--cwd", default=".")
    sub.add_parser("cheatsheet"); sub.add_parser("quiz")
    a = ap.parse_args(argv)

    if a.cmd == "simulate":
        run_agent_loop("The discount calculation gives wrong cents sometimes. Find and fix it, then verify.")
    elif a.cmd == "permissions":
        demo_permissions()
    elif a.cmd == "context":
        context_report(Path(a.path))
    elif a.cmd == "scaffold":
        scaffold(Path(a.target), a.force)
    elif a.cmd == "lab":
        return lab_check(Path(a.check))
    elif a.cmd == "headless":
        print(json.dumps(headless(a.prompt, a.allowed_tools, a.max_turns), indent=2))
    elif a.cmd == "sdk-demo":
        import asyncio
        asyncio.run(sdk_demo(a.prompt, a.cwd))
    elif a.cmd == "cheatsheet":
        print(CHEATSHEET)
    elif a.cmd == "quiz":
        quiz()
    return 0


if __name__ == "__main__":
    sys.exit(main())
