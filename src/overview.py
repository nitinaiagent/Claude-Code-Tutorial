"""One-page Claude Code overview -> .excalidraw (editable) + .png (rendered from the same layout).
Run: python overview.py
"""
import json, random
from html import escape
from pathlib import Path
import cairosvg

ROOT = Path(__file__).resolve().parent.parent
random.seed(7)
ORANGE, MAGENTA, PURPLE, BLUE, GREEN, INK, MUTED = "#FE7813", "#D04881", "#8863FC", "#4F9EF5", "#2F9E5B", "#1A1514", "#6E6461"
BG = {ORANGE: "#ffe8d6", MAGENTA: "#fce4ee", PURPLE: "#ece5ff", BLUE: "#e3efff", GREEN: "#dcf3e5", INK: "#f1edea", "none": "transparent"}
W, H = 1800, 1262
els = []          # excalidraw elements
svg = []          # svg fragments
HAND = "Segoe Print, Comic Sans MS, cursive"


def _base(kind, x, y, w, h, stroke, bg="transparent"):
    return {"id": f"e{len(els)}", "type": kind, "x": x, "y": y, "width": w, "height": h, "angle": 0,
            "strokeColor": stroke, "backgroundColor": bg, "fillStyle": "solid", "strokeWidth": 2,
            "strokeStyle": "solid", "roughness": 1, "opacity": 100, "groupIds": [], "frameId": None,
            "roundness": {"type": 3} if kind == "rectangle" else None, "seed": random.randint(1, 10**9),
            "version": 1, "versionNonce": random.randint(1, 10**9), "isDeleted": False,
            "boundElements": None, "updated": 1764547200000, "link": None, "locked": False}


def rect(x, y, w, h, color=INK, fill=True, sw=2, dashed=False):
    bg = BG.get(color, "#fff") if fill else "transparent"
    e = _base("rectangle", x, y, w, h, color, bg)
    e["strokeWidth"] = sw
    if dashed:
        e["strokeStyle"] = "dashed"
    els.append(e)
    da = ' stroke-dasharray="8 6"' if dashed else ""
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{bg}" stroke="{color}" stroke-width="{sw}"{da}/>')


def text(x, y, s, size=18, color=INK, bold=False, center_w=None):
    lines = s.split("\n")
    tw = max(len(l) for l in lines) * size * 0.56
    th = len(lines) * size * 1.25
    cx_svg = None
    if center_w:
        cx_svg = x + center_w / 2
        x = x + (center_w - tw) / 2
    e = _base("text", x, y, tw, th, color)
    e.update({"text": s, "originalText": s, "fontSize": size, "fontFamily": 1, "textAlign": "left",
              "verticalAlign": "top", "containerId": None, "lineHeight": 1.25, "autoResize": True})
    els.append(e)
    wt = "700" if bold else "400"
    for i, l in enumerate(lines):
        tx, anc = (cx_svg, "middle") if cx_svg else (x, "start")
        svg.append(f'<text x="{tx}" y="{y + size + i*size*1.25:.1f}" font-family="{HAND}" font-size="{size*0.86:.1f}" '
                   f'font-weight="{wt}" fill="{color}" text-anchor="{anc}" xml:space="preserve">{escape(l)}</text>')


def arrow(x1, y1, x2, y2, color=MUTED):
    e = _base("arrow", x1, y1, x2 - x1, y2 - y1, color)
    e.update({"points": [[0, 0], [x2 - x1, y2 - y1]], "lastCommittedPoint": None, "startBinding": None,
              "endBinding": None, "startArrowhead": None, "endArrowhead": "arrow", "roundness": {"type": 2}})
    els.append(e)
    import math
    a = math.atan2(y2 - y1, x2 - x1)
    p1 = (x2 - 14 * math.cos(a - .45), y2 - 14 * math.sin(a - .45))
    p2 = (x2 - 14 * math.cos(a + .45), y2 - 14 * math.sin(a + .45))
    svg.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="2.2"/>'
               f'<polyline points="{p1[0]:.1f},{p1[1]:.1f} {x2},{y2} {p2[0]:.1f},{p2[1]:.1f}" fill="none" stroke="{color}" stroke-width="2.2"/>')


def box(x, y, w, h, label, color, size=16):
    rect(x, y, w, h, color)
    n = label.count("\n") + 1
    text(x, y + (h - n * size * 1.25) / 2 - 2, label, size, INK, center_w=w)


def panel(i, title, color):
    col, row = i % 3, i // 3
    x, y = 40 + col * 585, 150 + row * 360
    rect(x, y, 555, 340, color, fill=False, sw=3)
    text(x + 20, y + 14, title, 24, color, bold=True)
    return x, y


# Title -------------------------------------------------------------------
text(40, 30, "Claude Code  ·  One-Page Overview", 44, INK, bold=True)
text(40, 96, "AI Agent Café  ·  Nitin Monga  ·  agent in your terminal that reads, edits, runs & verifies code", 18, MUTED)

# 1 What
x, y = panel(0, "1 · What is it?", ORANGE)
text(x + 20, y + 58, "An AI agent that explores your repo,\nedits files, runs commands & tests,\nand checks its own work.", 17)
box(x + 20, y + 170, 110, 60, "You", BLUE)
box(x + 185, y + 160, 170, 80, "Harness\n(your PC)", ORANGE)
box(x + 410, y + 160, 125, 80, "Claude\nmodel", PURPLE)
box(x + 185, y + 268, 350, 52, "files · shell · git · MCP", GREEN, 15)
arrow(x + 130, y + 200, x + 185, y + 200); arrow(x + 355, y + 190, x + 410, y + 190); arrow(x + 410, y + 215, x + 355, y + 215)
arrow(x + 270, y + 240, x + 270, y + 268)

# 2 Loop
x, y = panel(1, "2 · The agent loop", PURPLE)
box(x + 30, y + 70, 200, 64, "Gather context", BLUE)
box(x + 325, y + 70, 200, 64, "Think (model)", PURPLE)
box(x + 325, y + 235, 200, 64, "Act (tools)", ORANGE)
box(x + 30, y + 235, 200, 64, "Verify result", GREEN)
arrow(x + 230, y + 102, x + 325, y + 102); arrow(x + 425, y + 134, x + 425, y + 235)
arrow(x + 325, y + 267, x + 230, y + 267); arrow(x + 130, y + 235, x + 130, y + 134)
text(x + 175, y + 160, "repeat until no\ntool call → answer", 16, MUTED, center_w=200)

# 3 Context
x, y = panel(2, "3 · Context window = its memory", BLUE)
segs = [(.08, INK, "sys"), (.06, ORANGE, "md"), (.06, MAGENTA, "mcp"), (.2, PURPLE, "chat"), (.35, BLUE, "tool results"), (.25, "none", "free")]
cx = x + 25
for frac, c, lab in segs:
    w = 505 * frac
    rect(cx, y + 75, w, 56, c if c != "none" else INK, fill=(c != "none"), dashed=(c == "none"))
    text(cx + 4, y + 140, lab, 13, MUTED)
    cx += w
text(x + 25, y + 180, "/context  → see usage\n/compact  → summarise history\n/clear    → fresh start\nsubagents → keep noise out", 17)

# 4 Workflow
x, y = panel(3, "4 · Workflow that works", GREEN)
steps = [("Explore", BLUE), ("Plan", PURPLE), ("Code", ORANGE), ("Verify", GREEN), ("Commit", MAGENTA)]
for j, (s, c) in enumerate(steps):
    box(x + 20 + j * 106, y + 80, 92, 60, s, c, 15)
    if j < 4:
        arrow(x + 112 + j * 106, y + 110, x + 126 + j * 106, y + 110)
text(x + 20, y + 170, "Shift+Tab → plan mode (read-only)\nGive it a check: tests, lint, screenshot\nTests fail? paste error, loop again\nCommit small, review every diff", 17)

# 5 Extend
x, y = panel(4, "5 · Extend it", MAGENTA)
ext = [("CLAUDE.md\nalways loaded", ORANGE), ("Skills\non demand", MAGENTA), ("/commands\nyou trigger", PURPLE),
       ("Subagents\nown context", BLUE), ("Hooks\nalways run", GREEN), ("MCP\nexternal tools", INK)]
for j, (s, c) in enumerate(ext):
    box(x + 20 + (j % 3) * 175, y + 66 + (j // 3) * 100, 160, 84, s, c, 15)
text(x + 20, y + 280, "Plugins = bundle of all six  (/plugin)", 17, MAGENTA, bold=True)

# 6 Safety
x, y = panel(5, "6 · Stay in control", INK)
text(x + 20, y + 62, "Rules:  deny  >  ask  >  allow\n  Bash(npm test:*)   Edit(src/**)\n  Read(./.env) → deny\nModes: default · acceptEdits · plan · bypass\nEsc = stop   Esc Esc = rewind\nHooks = hard guardrails (exit 2 blocks)\nBypass only in a throw-away container", 18)

# 7 Commands
x, y = panel(6, "7 · Must-know commands", ORANGE)
text(x + 20, y + 60, "claude            start session\nclaude -p \"...\"   headless / scripts\nclaude -c         continue last\n/init  /clear  /compact  /context\n/model  /cost  /rewind  /resume\n/agents  /hooks  /mcp  /plugin\n@file   !cmd   Shift+Tab   Esc", 18)

# 8 Levels
x, y = panel(7, "8 · Learning path", BLUE)
lv = [("Beginner", GREEN, "install\nask & edit\n/init /clear\nreview diffs"),
      ("Intermediate", BLUE, "plan mode\npermissions\n/commands\nMCP · TDD"),
      ("Advanced", MAGENTA, "subagents\nhooks · skills\n-p · CI · SDK\nworktrees")]
for j, (t, c, b) in enumerate(lv):
    rect(x + 20 + j * 175, y + 66, 160, 250, c)
    text(x + 20 + j * 175, y + 78, t, 17, c, bold=True, center_w=160)
    text(x + 34 + j * 175, y + 120, b, 15.5)
    if j < 2:
        arrow(x + 180 + j * 175, y + 190, x + 195 + j * 175, y + 190)

# 9 Companies
x, y = panel(8, "9 · How companies use it", PURPLE)
text(x + 20, y + 60, "• Dev laptops: features, refactors, tests\n• PR bots: @claude in GitHub Actions\n• Headless jobs: triage, docs, migrations\n• Agent SDK: internal custom agents\n• Governance: managed settings, SSO\n• Bedrock / Vertex, OpenTelemetry\n• Pilot → shared plugin → org-wide", 18)

# Footer
text(40, 1222, "Built with the AI Agent Café brand · Claude Code Complete Tutorial · aiagentcafe.com", 15, MUTED)

# --- write excalidraw -------------------------------------------------------
doc = {"type": "excalidraw", "version": 2, "source": "https://excalidraw.com", "elements": els,
       "appState": {"gridSize": None, "viewBackgroundColor": "#ffffff"}, "files": {}}
(ROOT / "claude_code_overview.excalidraw").write_text(json.dumps(doc, indent=1), encoding="utf-8")

# --- write PNG --------------------------------------------------------------
s = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
     '<defs><linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="#FE7813"/><stop offset=".35" stop-color="#D04881"/>'
     '<stop offset=".65" stop-color="#8863FC"/><stop offset="1" stop-color="#51A7FD"/></linearGradient></defs>'
     f'<rect width="{W}" height="{H}" fill="#ffffff"/><rect x="40" y="128" width="420" height="5" rx="2" fill="url(#g)"/>'
     + "".join(svg) + "</svg>")
(ROOT / "images" / "overview_onepage.svg").write_text(s, encoding="utf-8")
cairosvg.svg2png(bytestring=s.encode(), write_to=str(ROOT / "claude_code_overview.png"), output_width=W * 2)
cairosvg.svg2png(bytestring=s.encode(), write_to=str(ROOT / "images" / "overview_onepage.png"), output_width=W)
print("wrote excalidraw + png,", len(els), "elements")
