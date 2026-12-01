"""Generate all tutorial diagrams as SVG + PNG (brand colours).
Run:  python diagrams.py   ->  ../images/*.svg and *.png
"""
from pathlib import Path
from html import escape
import math
import cairosvg

OUT = Path(__file__).resolve().parent.parent / "images"
OUT.mkdir(exist_ok=True)

ORANGE, MAGENTA, PURPLE, BLUE, GREEN = "#FE7813", "#D04881", "#8863FC", "#4F9EF5", "#3FAF6B"
INK, MUTED, LINE, TINT = "#1A1514", "#6E6461", "#E7E1DD", "#FAF7F5"
TINTS = {ORANGE: "#FFF3EA", MAGENTA: "#FDF1F5", PURPLE: "#F4EFFC", BLUE: "#EEF5FF", GREEN: "#EAF7EF", INK: "#F2EFED"}
FONT = "Segoe UI, Arial, sans-serif"
MONO = "Consolas, monospace"


class D:
    def __init__(self, w, h, title=None):
        self.w, self.h, self.el = w, h, []
        self.el.append(f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="18" fill="#FFFFFF" stroke="{LINE}" stroke-width="2"/>')
        if title:
            self.text(28, 44, title, 22, INK, weight=700)
            self.el.append(f'<rect x="28" y="56" width="120" height="4" rx="2" fill="url(#g)"/>')

    def text(self, x, y, s, size=14, color=INK, weight=400, anchor="start", mono=False, italic=False):
        fam = MONO if mono else FONT
        st = ' font-style="italic"' if italic else ""
        self.el.append(f'<text x="{x}" y="{y}" font-family="{fam}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}"{st}>{escape(s)}</text>')

    def box(self, x, y, w, h, title, lines=(), color=PURPLE, fill=None, tsize=15, lsize=12, mono_lines=False, center=False, r=10):
        fill = fill or TINTS.get(color, "#fff")
        self.el.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{color}" stroke-width="2"/>')
        cx = x + w / 2 if center else x + 14
        anc = "middle" if center else "start"
        ty = y + 24 if lines else y + h / 2 + tsize / 3
        self.text(cx, ty, title, tsize, color if color != INK else INK, 700, anc)
        for i, ln in enumerate(lines):
            self.text(cx, ty + 20 + i * (lsize + 6), ln, lsize, MUTED, 400, anc, mono=mono_lines)

    def arrow(self, x1, y1, x2, y2, color=MUTED, label=None, dash=False, lpos=0.5, loff=(0, -6), width=2):
        d = ' stroke-dasharray="6 5"' if dash else ""
        self.el.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}"{d}/>')
        a = math.atan2(y2 - y1, x2 - x1)
        p1 = (x2 - 11 * math.cos(a - 0.4), y2 - 11 * math.sin(a - 0.4))
        p2 = (x2 - 11 * math.cos(a + 0.4), y2 - 11 * math.sin(a + 0.4))
        self.el.append(f'<polygon points="{x2},{y2} {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}" fill="{color}"/>')
        if label:
            lx, ly = x1 + (x2 - x1) * lpos + loff[0], y1 + (y2 - y1) * lpos + loff[1]
            self.text(lx, ly, label, 11.5, color, 600, "middle")

    def path(self, d, color=MUTED, width=2, dash=False, end=None):
        ds = ' stroke-dasharray="6 5"' if dash else ""
        self.el.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}"{ds}/>')
        if end:
            (x2, y2), a = end
            p1 = (x2 - 11 * math.cos(a - 0.4), y2 - 11 * math.sin(a - 0.4))
            p2 = (x2 - 11 * math.cos(a + 0.4), y2 - 11 * math.sin(a + 0.4))
            self.el.append(f'<polygon points="{x2},{y2} {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}" fill="{color}"/>')

    def raw(self, s):
        self.el.append(s)

    def save(self, name):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}">'
               '<defs><linearGradient id="g" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="#FE7813"/>'
               '<stop offset=".35" stop-color="#D04881"/><stop offset=".65" stop-color="#8863FC"/><stop offset="1" stop-color="#51A7FD"/></linearGradient></defs>'
               + "".join(self.el) + "</svg>")
        (OUT / f"{name}.svg").write_text(svg, encoding="utf-8")
        cairosvg.svg2png(bytestring=svg.encode(), write_to=str(OUT / f"{name}.png"), output_width=self.w * 2)
        print("wrote", name)


# 1. Architecture ------------------------------------------------------------
def architecture():
    d = D(1000, 640, "Claude Code architecture: three layers")
    # surfaces
    d.text(28, 96, "1 · SURFACES (where you talk to it)", 12, MUTED, 700, mono=True)
    surf = ["Terminal CLI", "VS Code / JetBrains", "Desktop app", "Web & mobile", "GitHub Actions", "Agent SDK"]
    for i, s in enumerate(surf):
        d.box(28 + i * 158, 108, 146, 46, s, color=BLUE, tsize=13, center=True)
    d.arrow(500, 160, 500, 196, MUTED)
    # harness
    d.raw(f'<rect x="28" y="200" width="590" height="270" rx="14" fill="{TINT}" stroke="{ORANGE}" stroke-width="2.5"/>')
    d.text(44, 226, "2 · THE HARNESS (Claude Code on your machine)", 12, ORANGE, 700, mono=True)
    hb = [("Agent loop", ["prompt → model → tools → repeat"]),
          ("Context manager", ["CLAUDE.md, history, compaction"]),
          ("Tool runtime", ["Read, Edit, Bash, Grep, Web…"]),
          ("Permission engine", ["allow / ask / deny + modes"]),
          ("Hooks", ["your scripts on lifecycle events"]),
          ("Subagents & skills", ["isolated workers, know-how"])]
    for i, (t, l) in enumerate(hb):
        cx, cy = 42 + (i % 3) * 190, 244 + (i // 3) * 104
        d.box(cx, cy, 178, 88, t, l, color=ORANGE, fill="#FFFFFF", tsize=14, lsize=11)
    # model
    d.box(712, 200, 260, 120, "3 · Claude model", ["Anthropic API · Bedrock · Vertex", "Opus / Sonnet / Haiku", "returns text + tool_use blocks"], color=PURPLE, tsize=15)
    d.arrow(618, 250, 712, 250, PURPLE, "request", loff=(0, -8))
    d.arrow(712, 290, 618, 290, PURPLE, "tool_use", loff=(0, 16))
    # environment
    d.box(712, 346, 260, 124, "Your environment", ["files · shell · git · tests", "MCP servers (GitHub, DB, Jira…)", "web fetch / search"], color=GREEN, tsize=15)
    d.arrow(618, 400, 712, 400, GREEN, "execute", loff=(0, -8))
    d.arrow(712, 440, 618, 440, GREEN, "result", loff=(0, 16))
    # key idea
    d.raw(f'<rect x="28" y="496" width="944" height="118" rx="12" fill="{TINTS[PURPLE]}" stroke="{PURPLE}" stroke-width="1.5"/>')
    d.text(48, 526, "Key idea", 14, PURPLE, 700)
    d.text(48, 552, "The model never touches your disk. It only proposes tool calls; the harness running on YOUR", 13.5, INK)
    d.text(48, 574, "machine checks permissions, executes them, and feeds the results back. Everything the model", 13.5, INK)
    d.text(48, 596, "knows about your project arrives through the context window.", 13.5, INK)
    d.save("01_architecture")


# 2. Agent loop ----------------------------------------------------------------
def agent_loop():
    d = D(1000, 600, "Under the hood: the agentic loop")
    d.box(40, 100, 200, 70, "You", ["prompt / follow-up"], color=BLUE, center=True)
    d.box(390, 100, 220, 70, "Assemble context", ["system + CLAUDE.md + history"], color=INK, center=True, lsize=11)
    d.box(760, 100, 200, 70, "Claude model", ["think, decide next step"], color=PURPLE, center=True)
    d.arrow(240, 135, 390, 135)
    d.arrow(610, 135, 760, 135)
    # decision
    d.raw(f'<polygon points="860,220 960,280 860,340 760,280" fill="{TINTS[MAGENTA]}" stroke="{MAGENTA}" stroke-width="2"/>')
    d.text(860, 276, "tool_use", 13, MAGENTA, 700, "middle")
    d.text(860, 294, "in reply?", 12, MAGENTA, 600, "middle")
    d.arrow(860, 170, 860, 220)
    # yes path
    d.box(530, 248, 180, 64, "Permission check", ["hooks · rules · mode"], color=MAGENTA, center=True, lsize=11)
    d.arrow(760, 280, 710, 280, MAGENTA, "yes", loff=(0, -8))
    d.box(290, 248, 180, 64, "Execute tool", ["Read · Edit · Bash …"], color=GREEN, center=True, lsize=11)
    d.arrow(530, 280, 470, 280, GREEN)
    d.box(40, 248, 190, 64, "Observe result", ["appended to history"], color=GREEN, center=True, lsize=11)
    d.arrow(290, 280, 230, 280, GREEN)
    d.path("M135 248 C135 205 420 205 480 172", GREEN, end=((480, 172), -0.6))
    d.text(330, 246, "loop again", 12, GREEN, 700)
    # no path
    d.arrow(860, 340, 860, 392, INK, "no", lpos=0.5, loff=(18, 4))
    d.box(740, 392, 240, 64, "Final answer", ["turn ends, waits for you"], color=INK, center=True, lsize=11)
    # side notes
    d.raw(f'<rect x="40" y="350" width="660" height="220" rx="12" fill="{TINT}" stroke="{LINE}" stroke-width="1.5"/>')
    d.text(60, 380, "What one ‘turn’ really is", 15, INK, 700)
    notes = ["1. Each loop iteration is one API call: the WHOLE context is re-sent (prompt-cached).",
             "2. The model may call several tools in parallel in one reply (e.g. 3 Greps).",
             "3. Every tool result costs tokens. Big outputs fill the window fast.",
             "4. You can interrupt anytime with Esc; Esc Esc rewinds to a checkpoint.",
             "5. Loop ends when the model replies without tool_use, or hits a limit.",
             "6. Same loop powers subagents, headless -p mode and the Agent SDK."]
    for i, n in enumerate(notes):
        d.text(60, 410 + i * 26, n, 13, INK)
    d.save("02_agent_loop")


# 3. Context window ----------------------------------------------------------
def context_window():
    d = D(1000, 470, "Anatomy of the context window")
    segs = [("System prompt + tool defs", 0.08, INK), ("CLAUDE.md / memory", 0.05, ORANGE), ("Skills & MCP schemas", 0.06, MAGENTA),
            ("Conversation history", 0.20, PURPLE), ("Tool results (files, logs…)", 0.36, BLUE), ("Free space", 0.25, "#CFC8C4")]
    x, W, y = 40, 920, 100
    for name, frac, c in segs:
        w = W * frac
        d.raw(f'<rect x="{x}" y="{y}" width="{w}" height="56" fill="{c}" opacity="{0.25 if c=="#CFC8C4" else 0.9}"/>')
        x += w
    d.raw(f'<rect x="40" y="{y}" width="{W}" height="56" rx="6" fill="none" stroke="{INK}" stroke-width="2"/>')
    # legend
    lx = 40
    for i, (name, frac, c) in enumerate(segs):
        col, row = i % 3, i // 3
        px, py = 40 + col * 310, 190 + row * 30
        d.raw(f'<rect x="{px}" y="{py-12}" width="16" height="16" rx="3" fill="{c}"/>')
        d.text(px + 24, py + 1, f"{name}  ~{int(frac*100)}%", 13, INK)
    d.text(40, 268, "Typical mid-session fill (illustrative). Check yours anytime with /context.", 12.5, MUTED, italic=True)
    # compaction
    d.box(40, 290, 280, 150, "When it fills up…", ["auto-compact near the limit", "or run /compact yourself", "older turns → summary", "CLAUDE.md is re-read"], color=MAGENTA, lsize=12.5)
    d.arrow(320, 365, 370, 365, MAGENTA)
    d.box(370, 290, 280, 150, "Keep it lean", ["/clear between unrelated tasks", "use subagents for big searches", "@-mention exact files", "keep CLAUDE.md short"], color=GREEN, lsize=12.5)
    d.box(680, 290, 280, 150, "Why it matters", ["quality drops as context gets", "crowded (‘context rot’)", "cost ∝ tokens re-sent per turn", "the window is all it knows"], color=PURPLE, lsize=12.5)
    d.save("03_context_window")


# 4. Permission flow -----------------------------------------------------------
def permission_flow():
    d = D(1000, 520, "How a tool call gets approved")
    steps = [("Tool request", ["Bash(npm test)"], BLUE), ("PreToolUse hook", ["your script can", "block (exit 2)"], ORANGE),
             ("Deny rules", ["match → refuse"], MAGENTA), ("Allow / ask rules", ["match → run / ask"], PURPLE),
             ("Permission mode", ["default · acceptEdits", "plan · bypass"], INK)]
    for i, (t, l, c) in enumerate(steps):
        x = 30 + i * 192
        d.box(x, 100, 172, 96, t, l, color=c, tsize=14, lsize=11.5, center=True, mono_lines=(i == 0))
        if i:
            d.arrow(x - 20, 148, x, 148)
    d.arrow(890, 196, 890, 236)
    d.raw(f'<polygon points="890,236 970,286 890,336 810,286" fill="{TINTS[MAGENTA]}" stroke="{MAGENTA}" stroke-width="2"/>')
    d.text(890, 283, "need", 12, MAGENTA, 700, "middle")
    d.text(890, 299, "approval?", 12, MAGENTA, 700, "middle")
    d.box(560, 254, 200, 64, "Ask you", ["Yes · Yes, don't ask again · No"], color=MAGENTA, center=True, lsize=10.5)
    d.arrow(810, 286, 760, 286, MAGENTA, "yes", loff=(0, -8))
    d.box(320, 254, 190, 64, "Execute", ["sandbox (optional)"], color=GREEN, center=True, lsize=11)
    d.arrow(560, 286, 510, 286, GREEN)
    d.path("M890 336 L890 360 L415 360 L415 318", GREEN, end=((415, 318), -math.pi / 2))
    d.text(650, 378, "no → run directly", 12, GREEN, 700, "middle")
    d.box(40, 254, 230, 64, "PostToolUse hook", ["format, lint, log…"], color=ORANGE, center=True, lsize=11)
    d.arrow(320, 286, 270, 286, ORANGE)
    d.raw(f'<rect x="40" y="400" width="920" height="96" rx="12" fill="{TINT}" stroke="{LINE}"/>')
    d.text(60, 428, "Order of precedence:  deny  >  ask  >  allow.  Read-only tools (Read, Grep, Glob) run without asking.", 13.5, INK, 600)
    d.text(60, 454, "Rule syntax:  Bash(npm run test:*)   Edit(src/**)   Read(./.env)   WebFetch(domain:docs.python.org)   mcp__github__*", 12.5, PURPLE, mono=True)
    d.text(60, 478, "Shift+Tab cycles modes in the session. Never use bypass mode outside a disposable container.", 13, MUTED)
    d.save("04_permission_flow")


# 5. Extension map -------------------------------------------------------------
def extension_map():
    d = D(1000, 560, "Six ways to extend Claude Code")
    items = [("CLAUDE.md", "Always-on project memory", ["loaded every session", "conventions, commands, rules"], ORANGE),
             ("Skills", "On-demand know-how", ["only name+description loaded;", "body read when relevant"], MAGENTA),
             ("Slash commands", "Prompts YOU trigger", ["/review, /deploy …", "$ARGUMENTS placeholders"], PURPLE),
             ("Subagents", "Isolated specialist workers", ["own context + tool list", "return a summary"], BLUE),
             ("Hooks", "Deterministic automation", ["shell cmd on events", "format, block, notify"], GREEN),
             ("MCP servers", "External tools & data", ["GitHub, DBs, Jira, Figma…", "standard protocol"], INK)]
    for i, (t, sub, l, c) in enumerate(items):
        x, y = 30 + (i % 3) * 318, 90 + (i // 3) * 170
        d.box(x, y, 300, 150, t, [], color=c, tsize=17)
        d.text(x + 14, y + 52, sub, 13, c if c != INK else INK, 600)
        for j, ln in enumerate(l):
            d.text(x + 14, y + 80 + j * 22, ln, 12.5, MUTED)
    d.raw(f'<rect x="30" y="440" width="936" height="96" rx="12" fill="url(#g)" opacity="0.12"/>')
    d.raw(f'<rect x="30" y="440" width="936" height="96" rx="12" fill="none" stroke="{PURPLE}" stroke-width="2"/>')
    d.text(50, 472, "Plugins  =  a shareable bundle of all of the above", 17, INK, 700)
    d.text(50, 500, "Install from a marketplace with /plugin. Teams publish one plugin so every engineer gets the same", 13, MUTED)
    d.text(50, 520, "commands, agents, skills, hooks and MCP servers in one step.", 13, MUTED)
    d.save("05_extension_map")


# 6. Subagents -----------------------------------------------------------------
def subagents():
    d = D(1000, 470, "Subagents: delegate with a fresh context")
    d.box(330, 90, 340, 100, "Main agent", ["your conversation (context A)", "decides what to delegate"], color=PURPLE, center=True)
    subs = [("explorer", "search 200 files", BLUE), ("test-runner", "run & triage tests", GREEN), ("code-reviewer", "review the diff", ORANGE)]
    for i, (n, t, c) in enumerate(subs):
        x = 40 + i * 320
        d.box(x, 270, 280, 100, f"Subagent: {n}", [t, "own context window B/C/D"], color=c, lsize=12)
        d.arrow(500, 190, x + 140, 270, c, "task" if i == 0 else None, lpos=0.45, loff=(-20, 0))
        d.arrow(x + 180, 270, 520 + (i - 1) * 20, 190, c, dash=True)
    d.text(40, 214, "solid = task sent", 12.5, MUTED, 600)
    d.text(40, 234, "dashed = short summary back", 12.5, MUTED, 600)
    d.text(40, 410, "Why: the 50k tokens of search noise stay in the subagent; the main context stays clean.", 13.5, INK)
    d.text(40, 436, "Define in .claude/agents/<name>.md  (name, description, tools, model)  or create with /agents.", 13.5, MUTED)
    d.save("06_subagents")


# 7. Settings hierarchy --------------------------------------------------------
def settings_hierarchy():
    d = D(1000, 500, "Where configuration lives (highest wins)")
    lv = [("Enterprise managed settings", "managed-settings.json (IT-deployed, cannot be overridden)", MAGENTA),
          ("Command-line flags", "claude --model opus --permission-mode plan", ORANGE),
          ("Project local (personal)", ".claude/settings.local.json   (git-ignored)", PURPLE),
          ("Project shared (team)", ".claude/settings.json          (committed)", BLUE),
          ("User global", "~/.claude/settings.json        (all your projects)", GREEN)]
    for i, (t, p, c) in enumerate(lv):
        w = 560 - i * 40
        x = 40 + i * 20
        d.box(x, 86 + i * 62, w, 56, t, [p], color=c, tsize=14, lsize=11, mono_lines=True)
    d.arrow(20, 400, 20, 96, INK, width=2.5)
    d.text(650, 96, "Memory (CLAUDE.md) files", 16, INK, 700)
    mem = [("~/.claude/CLAUDE.md", "your personal style, everywhere"), ("./CLAUDE.md", "team rules, committed"),
           ("./sub/dir/CLAUDE.md", "loaded when Claude works there"), ("@docs/api.md", "import other files")]
    for i, (a, b) in enumerate(mem):
        d.box(650, 112 + i * 70, 320, 58, a, [b], color=ORANGE, tsize=13, lsize=11.5)
    d.text(40, 452, "Also in .claude/:  agents/   commands/   skills/   hooks scripts      and  .mcp.json  at repo root", 13, INK, mono=True)
    d.text(40, 478, "Rule of thumb: commit what the team needs, keep secrets and personal taste in *.local or ~/.claude", 13, MUTED)
    d.save("07_settings_hierarchy")


# 8. Learning path -------------------------------------------------------------
def learning_path():
    d = D(1000, 520, "Learning path")
    cols = [("Beginner", GREEN, ["Install & log in", "Ask about a codebase", "Make small edits", "Read diffs, accept/reject", "/init → CLAUDE.md", "/clear, /compact, /context", "Esc to stop, Esc Esc rewind"]),
            ("Intermediate", BLUE, ["Explore → Plan → Code → Commit", "Plan mode (Shift+Tab)", "Permission rules", "Custom slash commands", "MCP servers (GitHub, DB)", "@files, images, ! bash", "Test-driven loops"]),
            ("Advanced", MAGENTA, ["Subagents & skills", "Hooks for guardrails", "Headless -p in CI/CD", "GitHub Actions on PRs", "Parallel worktrees", "Agent SDK (Python/TS)", "Plugins, managed settings"])]
    for i, (t, c, items) in enumerate(cols):
        x = 30 + i * 320
        d.raw(f'<rect x="{x}" y="90" width="300" height="400" rx="14" fill="{TINTS[c]}" stroke="{c}" stroke-width="2"/>')
        d.raw(f'<rect x="{x}" y="90" width="300" height="52" rx="14" fill="{c}"/><rect x="{x}" y="125" width="300" height="17" fill="{c}"/>')
        d.text(x + 150, 124, t, 19, "#FFFFFF", 700, "middle")
        for j, it in enumerate(items):
            d.raw(f'<circle cx="{x+26}" cy="{176+j*44}" r="5" fill="{c}"/>')
            d.text(x + 42, 181 + j * 44, it, 14, INK)
        if i < 2:
            d.arrow(x + 300, 290, x + 320, 290, INK)
    d.save("08_learning_path")


# 9. Enterprise ------------------------------------------------------------------
def enterprise():
    d = D(1000, 560, "How companies deploy Claude Code")
    uses = [("Developer laptops", ["interactive sessions", "IDE + terminal"], BLUE),
            ("Pull-request automation", ["GitHub Actions / GitLab CI", "@claude review, fix CI"], PURPLE),
            ("Scheduled & headless jobs", ["claude -p in cron / CI", "triage, docs, migrations"], ORANGE),
            ("Custom internal agents", ["Agent SDK services", "support, SRE, data bots"], MAGENTA)]
    for i, (t, l, c) in enumerate(uses):
        d.box(30 + i * 240, 90, 222, 100, t, l, color=c, tsize=14, lsize=12)
        d.arrow(141 + i * 240, 190, 141 + i * 240, 236, c)
    d.raw(f'<rect x="30" y="236" width="942" height="150" rx="14" fill="{TINT}" stroke="{INK}" stroke-width="2"/>')
    d.text(50, 266, "Governance layer (set once by platform / IT team)", 15, INK, 700)
    gov = [("Managed settings", "deny rules, allowed MCP, disable bypass"), ("Identity & billing", "SSO, Team/Enterprise seats or API keys"),
           ("Model access", "Anthropic API, AWS Bedrock, Google Vertex"), ("Observability", "OpenTelemetry metrics, cost & usage")]
    for i, (a, b) in enumerate(gov):
        x = 50 + (i % 2) * 460
        y = 296 + (i // 2) * 44
        d.text(x, y, "■ " + a, 13.5, PURPLE, 700)
        d.text(x + 170, y, b, 12.5, MUTED)
    d.raw(f'<rect x="30" y="410" width="942" height="126" rx="14" fill="{TINTS[GREEN]}" stroke="{GREEN}" stroke-width="2"/>')
    d.text(50, 440, "Typical rollout", 15, GREEN, 700)
    ro = ["Pilot team (2-4 wks)", "Shared CLAUDE.md + plugin", "CI review bot", "Org-wide + metrics"]
    for i, r in enumerate(ro):
        d.box(50 + i * 228, 458, 200, 56, f"{i+1}. {r}", [], color=GREEN, fill="#FFFFFF", tsize=12.5, center=True)
        if i < 3:
            d.arrow(250 + i * 228, 486, 278 + i * 228, 486, GREEN)
    d.save("09_enterprise")


# 10. Workflow -----------------------------------------------------------------
def workflow():
    d = D(1000, 330, "The workflow that works: Explore → Plan → Code → Verify → Commit")
    st = [("Explore", ["read files, ask", "“don't code yet”"], BLUE), ("Plan", ["plan mode,", "review the plan"], PURPLE),
          ("Code", ["implement in", "small steps"], ORANGE), ("Verify", ["tests, lint,", "screenshots"], GREEN), ("Commit", ["message, PR,", "update docs"], MAGENTA)]
    for i, (t, l, c) in enumerate(st):
        x = 30 + i * 192
        d.box(x, 96, 170, 110, t, l, color=c, tsize=17, lsize=12.5, center=True)
        if i < 4:
            d.arrow(x + 170, 151, x + 192, 151)
    d.path("M806 206 C806 280 600 290 500 290 C300 290 115 280 115 206", GREEN, dash=True, end=((115, 208), -math.pi / 2))
    d.text(500, 284, "tests fail? loop back with the error output", 12.5, GREEN, 700, "middle")
    d.save("10_workflow")


if __name__ == "__main__":
    for f in (architecture, agent_loop, context_window, permission_flow, extension_map, subagents,
              settings_hierarchy, learning_path, enterprise, workflow):
        f()
