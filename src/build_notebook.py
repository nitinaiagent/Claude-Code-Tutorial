"""Build claude_code_tutorial.ipynb from claude_code_tutorial.py (single source of truth) + markdown.
Images are embedded as cell attachments so the notebook works anywhere.
"""
import base64, inspect, sys
from pathlib import Path
import nbformat as nbf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import claude_code_tutorial as cct  # noqa: E402

nb = nbf.v4.new_notebook()
cells = nb.cells


def md(text, images=()):
    c = nbf.v4.new_markdown_cell(text.strip())
    if images:
        c.attachments = {}
        for name in images:
            b = base64.b64encode((ROOT / "images" / name).read_bytes()).decode()
            c.attachments[name] = {"image/png": b}
    cells.append(c)


def code(src):
    cells.append(nbf.v4.new_code_cell(src.strip()))


def src(*objs):
    return "\n\n\n".join(inspect.getsource(o) for o in objs)


def fig(name, cap):
    return f"![{cap}](attachment:{name})\n\n*{cap}*"


# ---------------------------------------------------------------------------
md("""
# Claude Code: The Complete Tutorial
### AI Agent Café · Nitin Monga · Beginner → Advanced

This notebook is the hands-on companion to the PDF. It covers **theory, under-the-hood mechanics, code you can run, two case studies, and the cheat sheet**.

| Part | What you'll do | Level |
|---|---|---|
| 1 | What Claude Code is, architecture | Beginner |
| 2 | Under the hood: context window, permissions, the agentic loop (**runnable simulation, no API key**) | Beginner → Intermediate |
| 3 | Install, first session, daily commands | Beginner |
| 4 | Must know vs good to know | All |
| 5 | Intermediate: CLAUDE.md, plan mode, permissions, commands, MCP | Intermediate |
| 6 | Advanced: subagents, skills, hooks, headless, CI, SDK, plugins (**scaffold every config file**) | Advanced |
| 7 | How companies use it | All |
| 8 | Case study: ShopLite discount codes (runnable code + tests) | Intermediate |
| 9 | Hands-on lab: you execute, step by step (+ auto-checker) | All |
| 10 | Cheat sheet, overview, quiz | All |

> Everything runs offline **except** the cells marked `LIVE`, which need Claude Code installed and logged in. Set `RUN_LIVE = True` to enable them.
""")
code("""
RUN_LIVE = False   # set True to run cells that call the real Claude Code CLI / Agent SDK
import sys, json, re, shutil, subprocess, tempfile, textwrap, fnmatch
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable
from __future__ import annotations if False else None
print(sys.version)
""".replace("from __future__ import annotations if False else None\n", ""))

# 1 ------------------------------------------------------------------------
md("""
## Part 1 · What Claude Code is  `Beginner`

Claude Code is Anthropic's **agentic coding tool**. Unlike a chat assistant (you paste code, it replies), Claude Code runs a **loop on your machine**: the model explores your repo, decides what to do, uses tools (read, edit, bash, git, MCP…), checks the result, and repeats until the task is done.

| Chat assistant | Claude Code (agent) |
|---|---|
| You paste code in | Explores your repo by itself |
| No access to files/shell | Edits files, runs tests, uses git |
| You verify everything | Verifies its own work and retries |
| One reply per message | Many tool steps per message |

**Surfaces:** terminal CLI · VS Code / JetBrains · Desktop app · Web & mobile · GitHub Actions · Agent SDK.

**Key idea:** the model never touches your disk. It *proposes* tool calls; the **harness** on your machine checks permissions, runs them, and feeds results back. Everything the model knows arrives through the **context window**.
""" + "\n\n" + fig("01_architecture.png", "Figure 1 · Surfaces → harness → model"), ["01_architecture.png"])

# 2 ------------------------------------------------------------------------
md("""
## Part 2 · Under the hood  `Beginner → Intermediate`

Three ideas explain almost every behaviour you'll see:

1. **The context window** is the model's only memory.
2. **The permission engine** decides whether each tool call runs, asks, or is refused.
3. **The agentic loop** ties it together: one user turn = many model calls.

### 2.1 The context window
""" + fig("03_context_window.png", "Figure 2 · Tool results usually dominate the window"), ["03_context_window.png"])
md("Below is a tiny model of the window (≈4 characters per token). `/context` in Claude Code shows the real breakdown; `/compact` summarises history.")
code(src(cct.estimate_tokens).replace("def estimate_tokens", "CHARS_PER_TOKEN = 4\nCONTEXT_LIMIT = 200_000\n\ndef estimate_tokens") + "\n\n\n" + src(cct.ContextWindow))
code("""
ctx = ContextWindow()
ctx.add("system + tools", "x" * 60_000)
ctx.add("CLAUDE.md", "x" * 6_000)
ctx.add("conversation", "x" * 120_000)
ctx.add("tool results", "x" * 400_000)     # a few big file reads and test logs
print(ctx.report())
print()
ctx.compact()                               # what /compact does conceptually
print(ctx.report())
""")
md("""
**Takeaway:** tool output fills the window fastest. Use `/clear` between unrelated tasks, `/compact <focus>` in long sessions, and **subagents** for noisy searches.

### 2.2 The permission engine
""" + fig("04_permission_flow.png", "Figure 3 · Hooks → deny → ask → allow → mode"), ["04_permission_flow.png"])
md("A faithful mini-implementation of the rules. Syntax is the same you'll put in `.claude/settings.json`.")
code("READ_ONLY_TOOLS = {'Read', 'Glob', 'Grep'}\nEDIT_TOOLS = {'Edit', 'Write'}\n\n\n" + src(cct._rule_matches, cct.PermissionEngine, cct.block_dangerous_hook))
code(src(cct.demo_permissions) + "\n\ndemo_permissions()")
md("""
**Try it:** add `"Bash(npm install)"` to `allow`, or switch a case to `mode="bypassPermissions"` and see what changes. Notice that **deny rules and hooks still win in every mode**.

### 2.3 The agentic loop
""" + fig("02_agent_loop.png", "Figure 4 · The loop ends when the model replies without a tool call"), ["02_agent_loop.png"])
md("""
Below is a working loop. The **model is scripted** (so it runs offline), but the **tools are real** (they read, edit and run code in a temporary demo repo) and the **permission engine is real**. The task: fix a float-rounding bug in money code.
""")
code(src(cct.tool_glob, cct.tool_grep, cct.tool_read, cct.tool_edit, cct.tool_bash))
code(src(cct.ScriptedModel, cct.make_demo_repo))
code(src(cct.run_agent_loop))
code('answer = run_agent_loop("The discount calculation gives wrong cents sometimes. Find and fix it, then verify.")')
md("""
**What to notice**

- Every iteration is **one model call** and the *whole* context is re-sent (prompt caching makes this cheap).
- The model **explores before acting** (Glob → Grep → Read), then edits, then **verifies** with a test.
- Read-only tools ran freely; edits fell to *ask*; the test command was pre-allowed by a rule.
- The loop ended only when the reply contained **no tool call**.

That's exactly what happens in Claude Code, in subagents, in `claude -p` and in the Agent SDK.
""")

# 3 ------------------------------------------------------------------------
md("""
## Part 3 · Install and first session  `Beginner`

```bash
# macOS / Linux / WSL
curl -fsSL https://claude.ai/install.sh | bash
# Windows PowerShell
irm https://claude.ai/install.ps1 | iex
# or npm (Node 18+)
npm install -g @anthropic-ai/claude-code
claude doctor
```

Log in on first run with a Claude Pro/Max/Team/Enterprise account, or a Console API key (or Bedrock / Vertex for companies).

```text
cd my-project
claude
> what does this project do? give me a 5-bullet tour
> /init
> add input validation to the signup form and run the tests
```

### Daily controls

| Input | Effect |
|---|---|
| `@path/file` | add file to context |
| `!cmd` | run shell yourself; output goes to context |
| **Esc** / **Esc Esc** | interrupt / rewind to checkpoint |
| **Shift+Tab** | cycle modes: normal → auto-accept edits → plan |
| `/init` `/clear` `/compact` `/context` | memory & context hygiene |
| `/model` `/cost` `/usage` `/resume` `/rewind` | model, spend, sessions |

### Prompt formula
**Context** (which files, what's wrong) + **Goal** (what done looks like) + **Constraints** (style, libs, don't touch X) + **Verification** (how to prove it).

> ❌ "Add tests" → ✅ "Add pytest tests for `parse_invoice` covering empty, negative and currency edge cases. No mocks."
""")
code("""
# LIVE: check whether Claude Code is installed on this machine
exe = shutil.which("claude")
print("claude found at:", exe or "NOT INSTALLED")
if exe and RUN_LIVE:
    print(subprocess.run([exe, "--version"], capture_output=True, text=True).stdout)
""")

# 4 ------------------------------------------------------------------------
md("""
## Part 4 · Must know vs good to know

| Must know (essential) | Good to know (power-ups) |
|---|---|
| Agent loop: read → act → verify → repeat | Prompt caching; stable context is cheaper |
| Context is its only memory: `/clear` `/compact` `/context` | Subagents keep the main context clean |
| CLAUDE.md is loaded every session | Skills load only when relevant |
| Permission prompts, modes, plan mode | Fine-grained allow/deny rules |
| Review every diff; git is your undo | Checkpoints `/rewind`; parallel worktrees |
| Explore → Plan → Code → Verify → Commit | TDD loops; screenshot-driven UI work |
| `@file`, `!cmd`, Esc, Esc Esc | Custom slash commands with `$ARGUMENTS` |
| Never paste secrets; deny `.env` | Hooks: auto-format, guardrails, notifications |
| Pick a model with `/model` | MCP servers: GitHub, DBs, Jira, browsers |
| Bypass mode only in a throw-away container | Headless `-p`, GitHub Actions, Agent SDK, plugins |

**Classic mistakes:** one giant session for everything · coding before a plan · accepting edits without tests.
""")

# 5 ------------------------------------------------------------------------
md("""
## Part 5 · Intermediate: workflow and control  `Intermediate`
""" + fig("10_workflow.png", "Figure 5 · Explore → Plan → Code → Verify → Commit") + """

**CLAUDE.md** is the project brain: commands, architecture, conventions, gotchas. Keep it short and specific; it costs tokens on every turn. Locations: `~/.claude/CLAUDE.md` (you), `./CLAUDE.md` (team), sub-folder CLAUDE.md (loaded when working there), `@path` imports.

**Plan mode** (Shift+Tab or `--permission-mode plan`): read-only research, then a plan you approve.

**Custom slash commands:** `.claude/commands/<name>.md` → `/name`, with `$ARGUMENTS`.

**MCP:** `claude mcp add --transport http github https://api.githubcopilot.com/mcp/` · `claude mcp add pg -- npx -y @modelcontextprotocol/server-postgres URL` · `/mcp`.
""", ["10_workflow.png"])
md("Let's inspect the CLAUDE.md, settings and command templates this tutorial generates:")
code("""
import claude_code_tutorial as cct   # the companion .py file in the same folder
for name in ["CLAUDE.md", ".claude/settings.json", ".claude/commands/fix-issue.md"]:
    print(f"──── {name} ────")
    print(textwrap.dedent(cct.SCAFFOLD[name]))
""")

# 6 ------------------------------------------------------------------------
md("""
## Part 6 · Advanced: scale, automate, extend  `Advanced`
""" + fig("05_extension_map.png", "Figure 6 · Six extension points; plugins bundle them") + "\n\n" + fig("06_subagents.png", "Figure 7 · Subagents get their own context window"), ["05_extension_map.png", "06_subagents.png"])
md("""
| Extension | Loaded | Use for |
|---|---|---|
| CLAUDE.md | every session | conventions, commands |
| Skills (`.claude/skills/*/SKILL.md`) | name+description always; body on demand | procedures, know-how, scripts |
| Slash commands | when you type them | repeatable prompts |
| Subagents (`.claude/agents/*.md`) | when delegated | isolated, specialised work |
| Hooks (settings.json) | always, deterministically | formatting, blocking, notifications |
| MCP (`.mcp.json`) | tool schemas at start | external systems |

**Hooks:** `PreToolUse`, `PostToolUse`, `UserPromptSubmit`, `Stop`, `SubagentStop`, `Notification`, `SessionStart`, `SessionEnd`, `PreCompact`. JSON payload on stdin; **exit 2 = block** and stderr is fed back to Claude.

### Scaffold a fully configured project
""")
code("""
demo = Path(tempfile.mkdtemp(prefix="cc_scaffold_"))
cct.scaffold(demo)
print()
for p in sorted(demo.rglob("*")):
    if p.is_file():
        print(" ", p.relative_to(demo))
""")
md("Test the generated **PreToolUse hook** exactly as Claude Code would call it (JSON on stdin, exit code 2 = block):")
code("""
hook = demo / ".claude/hooks/block_dangerous.py"
for cmd in ["pytest -q", "rm -rf / --no-preserve-root", "git push origin main --force", "cat .env"]:
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}})
    r = subprocess.run([sys.executable, str(hook)], input=payload, capture_output=True, text=True)
    print(f"exit {r.returncode}  {'BLOCK' if r.returncode == 2 else 'ok   '}  {cmd:<32} {r.stderr.strip()}")
""")
md("""
### Headless mode, CI and the Agent SDK

```bash
claude -p "summarise the last 10 commits"
git diff main | claude -p "review this diff for security issues" --output-format json
claude -p "fix lint errors" --allowedTools "Edit,Bash(ruff:*)" --max-turns 10
```

GitHub Actions: run `/install-github-app`, then use `anthropics/claude-code-action@v1` (template generated above in `.github/workflows/claude-review.yml`).

Parallel work: `git worktree add ../feature-a -b feature-a` and run one `claude` per worktree.
""" + "\n\n" + fig("07_settings_hierarchy.png", "Figure 8 · Configuration precedence"), ["07_settings_hierarchy.png"])
code(src(cct.headless) + """

# LIVE
if RUN_LIVE:
    print(json.dumps(headless("In one sentence, what is in this folder?", allowed_tools="Read,Glob"), indent=2)[:1500])
else:
    print("RUN_LIVE is False: skipped. Command that would run:")
    print('claude -p "In one sentence, what is in this folder?" --output-format json --max-turns 5 --allowedTools Read,Glob')
""")
code(src(cct.sdk_demo) + """

# LIVE  (pip install claude-agent-sdk)
if RUN_LIVE:
    await sdk_demo("How many Python files are in this folder and what do they do?")
else:
    print("RUN_LIVE is False: skipped.")
""")

# 7 ------------------------------------------------------------------------
md("""
## Part 7 · How companies use Claude Code
""" + fig("09_enterprise.png", "Figure 9 · Usage patterns on a shared governance layer") + """

| Team | Typical use | Features |
|---|---|---|
| Product engineering | features, refactors, tests, onboarding | plan mode, CLAUDE.md, worktrees |
| Platform / DevEx | shared plugins, PR review bot, migrations | plugins, Actions, `-p` |
| SRE / Infra | incident triage, logs, IaC changes | MCP, hooks |
| Security | diff reviews, dependency audits | `/security-review`, deny rules |
| Data / ML | notebooks, SQL, pipelines | MCP (DB), notebook editing |
| Non-engineers | internal tools, docs, automations | desktop app, skills |

**Mature setup:** reviewed CLAUDE.md in every repo · committed `.claude/settings.json` · internal plugin marketplace · managed settings (deny secrets, disable bypass) · PR bots with human approval · Bedrock/Vertex or Team/Enterprise plans · OpenTelemetry metrics.

**Rollout:** pilot (2–4 weeks) → shared CLAUDE.md + plugin → CI review bot → org-wide with metrics.
""", ["09_enterprise.png"])

# 8 ------------------------------------------------------------------------
md("""
## Part 8 · Case study: ShopLite discount codes  `Intermediate`

**Situation:** a 6-engineer startup (fictional) with a FastAPI backend needs discount codes (percent or fixed, expiry, usage limits). They've had float-rounding bugs before; reviews are a bottleneck.

| Phase | What they did with Claude Code |
|---|---|
| 1 Setup | `/init` → trimmed CLAUDE.md ("Decimal, cents, discount before tax"); permissions; `ruff format` PostToolUse hook |
| 2 Explore | "Read cart.py and checkout.py, explain totals and tax. Don't code yet." |
| 3 Plan | plan mode → files, functions, tests; **risk: concurrent redemptions** → row lock |
| 4 Code | service below + tests |
| 5 Verify | 9 tests, 97% coverage; **code-reviewer subagent** caught a race in the router |
| 6 Ship | conventional commit, PR, GitHub Action review, human merge |

Here is the core service and its tests. **Run them:**
""")
code('''
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from enum import Enum

class Kind(str, Enum):
    PERCENT = "percent"
    FIXED = "fixed"

class DiscountError(ValueError):
    pass

@dataclass
class DiscountCode:
    code: str
    kind: Kind
    value: Decimal
    expires_at: datetime | None = None
    max_uses: int | None = None
    used: int = 0

def validate(dc: DiscountCode, now: datetime | None = None) -> None:
    now = now or datetime.now(timezone.utc)
    if dc.expires_at and now >= dc.expires_at:
        raise DiscountError(f"Code {dc.code} has expired")
    if dc.max_uses is not None and dc.used >= dc.max_uses:
        raise DiscountError(f"Code {dc.code} has reached its usage limit")
    if dc.value <= 0 or (dc.kind is Kind.PERCENT and dc.value > 100):
        raise DiscountError("Invalid discount value")

def apply_discount(subtotal: Decimal, dc: DiscountCode, now: datetime | None = None) -> Decimal:
    """Return the new subtotal. Applied BEFORE tax. Never below zero."""
    validate(dc, now)
    off = subtotal * dc.value / Decimal(100) if dc.kind is Kind.PERCENT else dc.value
    return max(subtotal - off, Decimal("0")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
''')
code('''
NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)

def expect_error(fn, match):
    try:
        fn(); raise AssertionError("expected DiscountError")
    except DiscountError as e:
        assert match in str(e), e

tests = {
    "percent rounds half up": lambda: apply_discount(Decimal("19.99"), DiscountCode("SAVE15", Kind.PERCENT, Decimal("15")), NOW) == Decimal("16.99"),
    "fixed never negative":   lambda: apply_discount(Decimal("4.50"), DiscountCode("TENOFF", Kind.FIXED, Decimal("10")), NOW) == Decimal("0.00"),
    "expired rejected":       lambda: expect_error(lambda: apply_discount(Decimal("50"), DiscountCode("OLD", Kind.FIXED, Decimal("5"), expires_at=NOW - timedelta(days=1)), NOW), "expired") is None,
    "usage limit":            lambda: expect_error(lambda: apply_discount(Decimal("50"), DiscountCode("ONCE", Kind.FIXED, Decimal("5"), max_uses=1, used=1), NOW), "usage limit") is None,
    "percent > 100 invalid":  lambda: expect_error(lambda: apply_discount(Decimal("50"), DiscountCode("X", Kind.PERCENT, Decimal("150")), NOW), "Invalid") is None,
}
for name, t in tests.items():
    print(("✅" if t() else "❌"), name)
''')
md("""
**Lessons:** precise context prevents whole bug classes · plan mode surfaces risks early · hooks beat hopeful instructions · a reviewer subagent with fresh context catches what the author agent missed.
""")

# 9 ------------------------------------------------------------------------
md("""
## Part 9 · Hands-on lab: you execute, step by step

Build a Python **Expense Tracker CLI** with Claude Code. Do each step in your terminal, then tick it off. Run the checker cell at the end.

| # | Do this | Checkpoint |
|---|---|---|
| 1 | `mkdir expense-tracker && cd expense-tracker && git init && python -m venv .venv` → activate → `pip install pytest` | empty repo + venv |
| 2 | `claude` → `/help`, `/model`, `/context` | you know the controls |
| 3 | **Shift+Tab → plan mode**. Prompt: *"Python CLI expense tracker: add &lt;amount&gt; &lt;category&gt; [--note], list [--category], summary, delete &lt;id&gt;. Store in expenses.json. argparse + Decimal. Package expense_tracker/ (cli.py, storage.py, models.py), tests/ with pytest. Propose a plan; don't code yet."* | plan shown; request one change; approve |
| 4 | Accept edits one by one (read diffs). Allow pytest permanently. | `python -m expense_tracker.cli add 12.50 food` works, `pytest -q` green |
| 5 | `/init`, then *"Add rules: money is always Decimal; every new command needs a test. Keep under 30 lines."* Commit with `!git add -A && git commit -m "feat: v1"` | CLAUDE.md committed |
| 6 | *"Add `export --csv out.csv`. Write failing tests first and show them failing, then implement. Don't change the tests."* | red → green |
| 7 | Create `.claude/settings.json` with allow `pytest`, deny `Read(./.env)` | pytest runs without prompts; .env refused |
| 8 | `pip install ruff`; add PostToolUse hook `ruff format . --quiet` | `/hooks` shows it; edits auto-format |
| 9 | `.claude/commands/add-command.md` with `$ARGUMENTS`; run `/add-command budget <category> <limit>` | new command + tests |
| 10 | `/agents` → create a read-only reviewer; *"Use the reviewer on uncommitted changes"* | review report |
| 11 | `/context` → `/compact keep the commands list` → `/context` → `/clear` | you can explain each |
| 12 | Exit, then `claude -p "List the CLI commands as a markdown table" > COMMANDS.md` | file generated headlessly |
| 13 | Bonus: `pip install claude-agent-sdk` and run the SDK cell in Part 6 | agent from Python |
""")
code(src(cct.lab_check) + """

LAB_DIR = Path("./expense-tracker")    # change to where you built the lab
if LAB_DIR.exists():
    lab_check(LAB_DIR)
else:
    print(f"{LAB_DIR.resolve()} not found yet. Build the lab, then re-run this cell.")
""")

# 10 -----------------------------------------------------------------------
md("""
## Part 10 · Cheat sheet, overview, quiz
""" + fig("overview_onepage.png", "One-page overview (also as claude_code_overview.excalidraw / .png)") + "\n\n" + fig("08_learning_path.png", "Learning path"), ["overview_onepage.png", "08_learning_path.png"])
code("print(cct.CHEATSHEET)")
md("**Quick self-test** (answers revealed below each question):")
code("""
for i, (q, opts, ans) in enumerate(cct.QUIZ, 1):
    print(f"Q{i}. {q}")
    for j, o in enumerate(opts):
        print(f"     {'→' if j == ans else ' '} {o}")
""")
md("""
### Where to go next
- Official docs: https://docs.claude.com/en/docs/claude-code
- Run `python claude_code_tutorial.py --help` for all companion commands.
- Open `claude_code_overview.excalidraw` at excalidraw.com to edit the one-page overview.

*AI Agent Café · Nitin Monga · Agentic AI Bootcamp · aiagentcafe.com*
""")

nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
out = ROOT / "claude_code_tutorial.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")
