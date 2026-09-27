#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate AGINT v0.8.6 system architecture SVG (single-file, no external deps)."""

W = 1280
H = 1180

# ---- palette ----
BG      = "#f7f8fa"
INK     = "#1f2937"
MUTED   = "#6b7280"
DSH     = "#6b7280"
BUNDLE  = "#4f46e5"
PRESET  = "#6366f1"
DATA    = "#0891b2"
LOOP    = "#dc2626"
CARD_HDR = {
    "记忆与知识":       "#0ea5e9",
    "调度与治理":       "#10b981",
    "反思与进化":       "#f59e0b",
    "D-QAF 质量层":     "#ef4444",
    "进化闭环引擎":     "#8b5cf6",
    "自进化执行层":     "#ec4899",
    "观测与基础设施":   "#14b8a6",
}

groups = [
    ("记忆与知识", "4", ["memory", "wiki", "memory-provider", "search-tools"]),
    ("调度与治理", "4", ["cron", "rules", "metrics", "tool-stats"]),
    ("反思与进化", "5", ["dream", "evolve", "evolution-memory", "diagnosis", "curriculum"]),
    ("D-QAF 质量层", "6+2", ["quality", "quality-sdk", "quality-static",
                           "quality-sandbox", "quality-eval", "quality-report",
                           "（+contract/policy 嵌套）"]),
    ("进化闭环引擎", "5", ["mutator", "population", "abtest", "mount", "evolution-driver"]),
    ("自进化执行层", "5", ["skill-autocreate", "curator", "skill-graph",
                         "trajectory", "compress-guard"]),
    ("观测与基础设施", "5", ["self-model", "event-bus", "restart",
                          "session-extract", "ov-strategy"]),
]

def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

parts = []
parts.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
             f'viewBox="0 0 {W} {H}" font-family="\'Segoe UI\',\'PingFang SC\',\'Microsoft YaHei\',sans-serif">')
parts.append(f'<rect width="{W}" height="{H}" fill="{BG}"/>')

# ---- defs: arrowhead ----
parts.append('<defs>')
parts.append('<marker id="ah" markerWidth="10" markerHeight="10" refX="8" refY="3" '
             'orient="auto" markerUnits="strokeWidth">'
             '<path d="M0,0 L8,3 L0,6 Z" fill="#374151"/></marker>')
parts.append('</defs>')

# ---- title ----
parts.append(f'<text x="{W//2}" y="38" text-anchor="middle" font-size="26" font-weight="700" fill="{INK}">AGINT 系统架构图 · v0.8.6</text>')
parts.append(f'<text x="{W//2}" y="62" text-anchor="middle" font-size="14" fill="{MUTED}">34 host Services · 24 preset 工具行 · 16 cron job · 基于 dsh bundle <tspan font-family="monospace">@agint/host</tspan></text>')

# ---- helper: box ----
def box(x, y, w, h, fill, stroke=None, rx=10):
    s = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"'
    if stroke:
        s += f' stroke="{stroke}" stroke-width="1.5"'
    s += '/>'
    return s

def center_text(x, y, w, text, size, weight, color, anchor="middle"):
    return (f'<text x="{x + w/2}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
            f'font-weight="{weight}" fill="{color}">{esc(text)}</text>')

# ---- dsh runtime ----
dsh_y = 80
parts.append(box(W//2-300, dsh_y, 600, 54, "#e5e7eb", stroke=DSH))
parts.append(center_text(W//2-300, dsh_y+34, 600,
                         "dsh (upstream runtime)  —  presets: code / cordis / minimal / standard + user-patch 注入",
                         14, 600, INK))

# arrow
parts.append(f'<line x1="{W//2}" y1="{dsh_y+54}" x2="{W//2}" y2="{dsh_y+78}" stroke="#374151" stroke-width="2" marker-end="url(#ah)"/>')

# ---- bundle layer ----
b_y = dsh_y + 84
parts.append(box(W//2-330, b_y, 660, 50, BUNDLE))
parts.append(center_text(W//2-330, b_y+32, 660,
                         "AGINT dsh bundle 层  @agint/host  (v0.8.2 起)  —  cordis.patch.yml 挂载 34 个 agint-*",
                         14, 700, "#ffffff"))

# arrow to grid
parts.append(f'<line x1="{W//2}" y1="{b_y+50}" x2="{W//2}" y2="{b_y+74}" stroke="#374151" stroke-width="2" marker-end="url(#ah)"/>')

# ---- service group cards (2-col grid, last row full width) ----
gx = 40
gw = 580
gh = 118
gy0 = b_y + 84
gap = 18
col2_x = gx + gw + 40

card_positions = []
# rows 1-3: 2 cards ; row 4: full width for 观测与基础设施
layout = [
    (gx, gy0), (col2_x, gy0),
    (gx, gy0 + (gh+gap)), (col2_x, gy0 + (gh+gap)),
    (gx, gy0 + 2*(gh+gap)), (col2_x, gy0 + 2*(gh+gap)),
    (gx, gy0 + 3*(gh+gap)),  # full width below
]
# assign groups to positions; last one (观测与基础设施) spans full width
assign = []
idx = 0
for gi, (name, cnt, plgs) in enumerate(groups):
    if gi == 6:
        # full width
        assign.append((name, cnt, plgs, gx, gy0 + 3*(gh+gap), W-80))
    else:
        px, py = layout[idx]
        idx += 1
        assign.append((name, cnt, plgs, px, py, gw))

for (name, cnt, plgs, px, py, pw) in assign:
    color = CARD_HDR[name]
    # card body
    parts.append(box(px, py, pw, gh, "#ffffff", stroke="#d1d5db"))
    # header strip
    parts.append(box(px, py, pw, 30, color, rx=0))
    # fix top corners rounding visually by overlaying rounded only at bottom — keep simple: header rect full width no rx
    parts.append(center_text(px, py+21, pw, f"{name}  （{cnt}）", 14, 700, "#ffffff"))
    # plugin chips
    chips = plgs
    # render as wrapped lines, 4 per line
    max_per_line = 4 if pw < 700 else 5
    lines = [chips[i:i+max_per_line] for i in range(0, len(chips), max_per_line)]
    ty = py + 52
    for ln in lines:
        text = "  ·  ".join(ln)
        parts.append(center_text(px, ty, pw, text, 12.5, 500, INK))
        ty += 20

# arrow from grid bottom center to preset
grid_bottom = gy0 + 3*(gh+gap) + gh
parts.append(f'<line x1="{W//2}" y1="{grid_bottom}" x2="{W//2}" y2="{grid_bottom+22}" stroke="#374151" stroke-width="2" marker-end="url(#ah)"/>')

# ---- preset tools ----
p_y = grid_bottom + 28
parts.append(box(W//2-330, p_y, 660, 48, PRESET))
parts.append(center_text(W//2-330, p_y+31, 660,
                         "preset (presets/agint)  —  24 个 model 工具行  +  7 skills  +  智进人格",
                         14, 700, "#ffffff"))

parts.append(f'<line x1="{W//2}" y1="{p_y+48}" x2="{W//2}" y2="{p_y+70}" stroke="#374151" stroke-width="2" marker-end="url(#ah)"/>')

# ---- runtime data ----
d_y = p_y + 76
parts.append(box(W//2-330, d_y, 660, 48, DATA))
parts.append(center_text(W//2-330, d_y+31, 660,
                         "Runtime 数据  —  $DSH_HOME/storages/agint_*（34 个独占域）+ $AGINT_HOME/{dreams,wiki,reviews,eval}",
                         13, 700, "#ffffff"))

# ---- closed loop band ----
loop_y = d_y + 76
parts.append(box(40, loop_y, W-80, 96, "#fef2f2", stroke=LOOP, rx=12))
parts.append(f'<text x="60" y="{loop_y+26}" font-size="15" font-weight="700" fill="{LOOP}">自进化闭环（v0.8.6 首次端到端跑通 + 实体存在性门）</text>')

nodes = ["diagnosis", "mutator", "population", "mount", "abtest", "qualityEvaluator", "evolution-memory"]
nx0 = 70
ny = loop_y + 58
nw = 150
nh = 26
step = (W - 160) / (len(nodes))
# draw nodes with arrows between
for i, n in enumerate(nodes):
    cx = nx0 + i*step
    parts.append(box(cx, ny, nw, nh, "#ffffff", stroke=LOOP, rx=6))
    parts.append(center_text(cx, ny+18, nw, n, 12, 600, INK))
    if i < len(nodes)-1:
        ax = cx + nw + 2
        parts.append(f'<line x1="{ax}" y1="{ny+nh/2}" x2="{ax+step-nw-4}" y2="{ny+nh/2}" stroke="{LOOP}" stroke-width="1.5" marker-end="url(#ah)"/>')
# return arrow (curve) from last back to first
last_cx = nx0 + (len(nodes)-1)*step
parts.append(f'<path d="M{last_cx+nw/2},{ny+nh} C{last_cx+nw/2},{loop_y+96} {nx0+nw/2},{loop_y+96} {nx0+nw/2},{ny+nh}" '
             f'fill="none" stroke="{LOOP}" stroke-width="1.5" stroke-dasharray="4 3" marker-end="url(#ah)"/>')

# footer note
parts.append(f'<text x="40" y="{H-14}" font-size="11" fill="{MUTED}">事实基准：源码 plugins/ 与 AGENTS.md「本机实况」围栏块（2026-09-27 实测）。文档随发版滞后，以本机实况为准。</text>')

parts.append('</svg>')

out = "\n".join(parts)
with open("D:/DSH/project源码/DSH-AGINT.wiki/assets/架构图-v0.8.6.svg", "w", encoding="utf-8") as f:
    f.write(out)
print("written", len(out), "bytes")
