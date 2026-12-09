"""Generate docs/assets/data-flow.svg: animated, hand-drawn style pipeline diagram.

Regenerate:  python docs/assets/generate/gen_flow.py docs/assets/data-flow.svg

Pure SVG + SMIL (no JavaScript), so GitHub renders the motion inside the README.
"""
import sys

OUT = sys.argv[1]

W, H = 1200, 820
CW, CH = 184, 116            # card size
XS = [40, 352, 664, 976]     # card x positions (4 columns)
R1, R2, R3 = 128, 362, 596   # row tops
C1, C2, C3 = R1 + CH / 2, R2 + CH / 2, R3 + CH / 2

BG = "#0b1020"
CARD = "#121a2e"
EDGE = "#2a3656"
INK = "#e6ebf5"
MUTED = "#8b97b3"
LINE = "#5b6b94"
DONE = "#3fb950"
WIP = "#d29922"
PLAN = "#8b97b3"
BRONZE = "#cd7f32"
SILVER = "#c0c8d8"
GOLD = "#e3b341"
BLUE = "#58a6ff"
RED = "#f85149"

FONT = "font-family=\"'Segoe UI', 'Inter', Helvetica, Arial, sans-serif\""


# ----------------------------------------------------------------------------- icons
def icon(kind, x, y, color):
    """24x24 generic line icons drawn at (x, y)."""
    s = f'stroke="{color}" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"'
    g = f'<g transform="translate({x},{y})" {s}>'
    if kind == "globe":
        g += '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>'
    elif kind == "robot":
        g += ('<rect x="4" y="8" width="16" height="12" rx="3"/><path d="M12 4v4M9 13h.01M15 13h.01M9 17h6"/>'
              '<circle cx="12" cy="3.5" r="1"/>')
    elif kind == "folder":
        g += '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>'
    elif kind == "spark":
        g += ('<circle cx="12" cy="12" r="3.2"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4'
              'M4.9 4.9l2.8 2.8M16.3 16.3l2.8 2.8M4.9 19.1l2.8-2.8M16.3 7.7l2.8-2.8"/>')
    elif kind == "table":
        g += '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M3 14h18M9 9v11M15 9v11"/>'
    elif kind == "star":
        g += '<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z"/>'
    elif kind == "terminal":
        g += '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9l3 3-3 3M12 15h5"/>'
    elif kind == "browser":
        g += ('<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 8.5h18"/>'
              '<circle cx="6" cy="6.3" r=".6"/><circle cx="8.3" cy="6.3" r=".6"/><path d="M7 13h10M7 16h6"/>')
    elif kind == "clock":
        g += '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>'
    elif kind == "api":
        g += '<path d="M8 4c-2 0-3 1-3 3v2c0 1.5-1 2.5-2 3 1 .5 2 1.5 2 3v2c0 2 1 3 3 3M16 4c2 0 3 1 3 3v2c0 1.5 1 2.5 2 3-1 .5-2 1.5-2 3v2c0 2-1 3-3 3"/>'
    elif kind == "brain":
        g += ('<circle cx="12" cy="12" r="2.2"/><circle cx="5" cy="6" r="1.8"/><circle cx="19" cy="6" r="1.8"/>'
              '<circle cx="5" cy="18" r="1.8"/><circle cx="19" cy="18" r="1.8"/>'
              '<path d="M6.5 7.2l3.8 3.3M17.5 7.2l-3.8 3.3M6.5 16.8l3.8-3.3M17.5 16.8l-3.8-3.3M6.8 6h10.4M6.8 18h10.4"/>')
    elif kind == "chat":
        g += '<path d="M4 5h16a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H10l-5 4v-4H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z"/><path d="M8 10h8M8 13h5"/>'
    elif kind == "phone":
        g += '<rect x="6" y="2.5" width="12" height="19" rx="2.5"/><path d="M10.5 18.5h3"/><path d="M9.5 9l2 2 3.5-4"/>'
    elif kind == "shield":
        g += '<path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z"/><path d="M12 8v5M12 16h.01"/>'
    return g + "</g>"


def pill(x, y, label, color):
    w = 26 + len(label) * 8
    return (f'<g transform="translate({x - w},{y})">'
            f'<rect width="{w:.0f}" height="20" rx="10" fill="{color}" fill-opacity=".14" stroke="{color}" stroke-opacity=".5"/>'
            f'<circle cx="10" cy="10" r="3.2" fill="{color}">'
            f'<animate attributeName="opacity" values="1;.35;1" dur="2s" repeatCount="indefinite"/></circle>'
            f'<text x="18" y="14.5" font-size="11.5" fill="{color}" {FONT} font-weight="700">{label}</text></g>')


def card(x, y, kind, accent, title, lines, status):
    color = {"done": DONE, "wip": WIP, "plan": PLAN}[status]
    label = {"done": "LIVE", "wip": "BUILDING", "plan": "PLANNED"}[status]
    out = [f'<g filter="url(#shadow)">',
           f'<rect x="{x}" y="{y}" width="{CW}" height="{CH}" rx="14" fill="{CARD}" stroke="{EDGE}" stroke-width="1.2"/>',
           f'<rect x="{x}" y="{y}" width="4" height="{CH}" rx="2" fill="{accent}"/>',
           '</g>',
           icon(kind, x + 16, y + 14, accent),
           f'<text x="{x + 48}" y="{y + 32}" font-size="18" font-weight="700" fill="{INK}" {FONT}>{title}</text>']
    for i, line in enumerate(lines):
        out.append(f'<text x="{x + 16}" y="{y + 60 + i * 19}" font-size="14" fill="{MUTED}" {FONT}>{line}</text>')
    out.append(pill(x + CW - 12, y + CH - 28, label, color))
    return "\n".join(out)


# ----------------------------------------------------------------------------- paths
# Each flow: (id, d, payload kind, duration, begin)
mid = lambda i: XS[i] + CW / 2
paths = {
    "p1": f"M{XS[0] + CW + 6} {C1} C {XS[0] + CW + 50} {C1 - 18}, {XS[1] - 50} {C1 + 18}, {XS[1] - 8} {C1}",
    "p2": f"M{XS[1] + CW + 6} {C1} C {XS[1] + CW + 50} {C1 + 16}, {XS[2] - 50} {C1 - 16}, {XS[2] - 8} {C1}",
    "p3": f"M{XS[2] + CW + 6} {C1} C {XS[2] + CW + 50} {C1 - 16}, {XS[3] - 50} {C1 + 16}, {XS[3] - 8} {C1}",
    "p4": f"M{mid(3) + 30} {R1 + CH + 6} C {mid(3) + 46} {R1 + CH + 60}, {mid(3) + 14} {R2 - 60}, {mid(3) + 30} {R2 - 8}",
    "p5": f"M{mid(3) - 40} {R1 + CH + 6} C {mid(3) - 60} {R1 + CH + 40}, {XS[3] - 40} {R1 + CH + 52}, {XS[3] - 62} {R1 + CH + 64}",
    "p6": f"M{XS[3] - 6} {C2} C {XS[3] - 50} {C2 + 18}, {XS[2] + CW + 50} {C2 - 18}, {XS[2] + CW + 8} {C2}",
    "p7": f"M{XS[2] - 6} {C2} C {XS[2] - 50} {C2 - 16}, {XS[1] + CW + 50} {C2 + 16}, {XS[1] + CW + 8} {C2}",
    "p8": f"M{XS[1] - 6} {C2} C {XS[1] - 50} {C2 + 16}, {XS[0] + CW + 50} {C2 - 16}, {XS[0] + CW + 8} {C2}",
    "p9": f"M{mid(0) - 30} {R2 + CH + 6} C {mid(0) - 46} {R2 + CH + 50}, {mid(0) - 14} {R3 - 50}, {mid(0) - 30} {R3 - 8}",
    "p10": f"M{XS[0] + CW + 6} {C3} C {XS[0] + CW + 50} {C3 - 18}, {XS[1] - 50} {C3 + 18}, {XS[1] - 8} {C3}",
    "p11": f"M{XS[1] + CW + 6} {C3} C {XS[1] + CW + 50} {C3 + 16}, {XS[2] - 50} {C3 - 16}, {XS[2] - 8} {C3}",
    "p12": f"M{XS[2] + CW + 6} {C3} C {XS[2] + CW + 50} {C3 - 16}, {XS[3] - 50} {C3 + 16}, {XS[3] - 8} {C3}",
    "p13": f"M{mid(2) + 30} {R2 + CH + 6} C {mid(2) + 46} {R2 + CH + 50}, {mid(2) + 14} {R3 - 50}, {mid(2) + 30} {R3 - 8}",
}
# Airflow triggers (thin dashed, from the band down to a card)
triggers = {f"t{i}": f"M{mid(i)} 82 L{mid(i)} {R1 - 6}" for i in (1, 3)}


def payload(kind, color):
    """Small moving file, centred on (0,0)."""
    if kind == "json":
        body = (f'<path d="M-10 -13h13l7 7v19h-20z" fill="{BG}" stroke="{color}" stroke-width="1.6"/>'
                f'<path d="M3 -13v7h7" fill="none" stroke="{color}" stroke-width="1.6"/>'
                f'<text x="-5" y="7" font-size="7.5" font-weight="700" fill="{color}" {FONT}>{{}}</text>')
    elif kind == "table":
        body = (f'<rect x="-11" y="-10" width="22" height="20" rx="3" fill="{BG}" stroke="{color}" stroke-width="1.6"/>'
                f'<path d="M-11 -3h22M-11 3h22M-3 -3v13M4 -3v13" stroke="{color}" stroke-width="1.2"/>')
    elif kind == "sql":
        body = (f'<rect x="-14" y="-9" width="28" height="18" rx="4" fill="{BG}" stroke="{color}" stroke-width="1.6"/>'
                f'<text x="-10" y="4" font-size="8.5" font-weight="700" fill="{color}" {FONT}>SQL</text>')
    elif kind == "msg":
        body = (f'<path d="M-12 -9h24a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2h-14l-6 5v-5h-4a2 2 0 0 1-2-2v-11a2 2 0 0 1 2-2z" fill="{BG}" stroke="{color}" stroke-width="1.6"/>'
                f'<path d="M-6 -2h12M-6 2h7" stroke="{color}" stroke-width="1.3"/>')
    else:  # bad file
        body = (f'<path d="M-9 -12h12l6 6v18h-18z" fill="{BG}" stroke="{color}" stroke-width="1.6"/>'
                f'<path d="M-4 -2l7 7M3 -2l-7 7" stroke="{color}" stroke-width="1.6"/>')
    return f'<g filter="url(#glow)">{body}</g>'


flows = [  # path, payload, colour, dur, begins
    ("p1", "json", BLUE, 2.6, [0, 1.3]),
    ("p2", "json", BRONZE, 2.6, [0.6, 1.9]),
    ("p3", "json", BRONZE, 2.6, [1.2, 2.5]),
    ("p4", "table", SILVER, 2.4, [0.4, 1.6]),
    ("p5", "bad", RED, 3.2, [1.0]),
    ("p6", "table", GOLD, 2.6, [0.8, 2.1]),
    ("p7", "sql", BLUE, 2.6, [0.2, 1.5]),
    ("p8", "sql", DONE, 2.6, [1.0, 2.3]),
    ("p9", "json", DONE, 2.4, [0.5, 1.7]),
    ("p10", "msg", "#a371f7", 2.6, [0.3, 1.6]),
    ("p11", "msg", "#a371f7", 2.6, [0.9, 2.2]),
    ("p12", "msg", DONE, 2.6, [1.4, 2.7]),
    ("p13", "json", GOLD, 2.8, [0.7]),
]

svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
       f'aria-label="CrossPrice data flow: sources, scrapers, Bronze, Spark, Silver, Gold, Trino, FastAPI, website, AI assistant, WhatsApp bot">',
       f'<title>CrossPrice data flow</title>',
       '<defs>',
       # hand-drawn wobble for the connector lines
       '<filter id="rough" x="-5%" y="-20%" width="110%" height="140%">'
       '<feTurbulence type="fractalNoise" baseFrequency="0.035" numOctaves="2" seed="7"/>'
       '<feDisplacementMap in="SourceGraphic" scale="4.2"/></filter>',
       '<filter id="glow" x="-80%" y="-80%" width="260%" height="260%">'
       '<feGaussianBlur stdDeviation="2.4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>',
       '<filter id="shadow" x="-10%" y="-10%" width="120%" height="130%">'
       '<feDropShadow dx="0" dy="6" stdDeviation="8" flood-color="#000" flood-opacity=".35"/></filter>',
       f'<pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="#1c2540"/></pattern>',
       f'<linearGradient id="band" x1="0" x2="1"><stop offset="0" stop-color="{BLUE}" stop-opacity=".16"/>'
       f'<stop offset="1" stop-color="#a371f7" stop-opacity=".10"/></linearGradient>',
       f'<marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
       f'<path d="M0 1L9 5L0 9" fill="none" stroke="{LINE}" stroke-width="1.6" stroke-linecap="round"/></marker>',
       '</defs>',
       f'<rect width="{W}" height="{H}" rx="20" fill="{BG}"/>',
       f'<rect width="{W}" height="{H}" rx="20" fill="url(#dots)"/>']

# Airflow band
svg += [f'<rect x="40" y="26" width="{W - 80}" height="56" rx="14" fill="url(#band)" stroke="{EDGE}" stroke-dasharray="6 5"/>',
        icon("clock", 58, 42, "#a371f7"),
        f'<text x="92" y="60" font-size="17" font-weight="700" fill="{INK}" {FONT}>Apache Airflow</text>',
        f'<text x="244" y="60" font-size="14.5" fill="{MUTED}" {FONT}>runs the whole pipeline every day at 07:30 Cairo time · retries · alerts on a missing store</text>',
        pill(W - 56, 45, "LIVE", DONE)]

for tid, d in triggers.items():
    svg.append(f'<path d="{d}" fill="none" stroke="#a371f7" stroke-opacity=".55" stroke-width="1.3" stroke-dasharray="3 6">'
               f'<animate attributeName="stroke-dashoffset" from="18" to="0" dur="1.4s" repeatCount="indefinite"/></path>')

# connectors: hand-drawn, marching dashes
for pid, d in paths.items():
    colour = RED if pid == "p5" else LINE
    svg.append(f'<path d="{d}" fill="none" stroke="{colour}" stroke-opacity="{.7 if pid == "p5" else 1}" stroke-width="2" '
               f'stroke-linecap="round" stroke-dasharray="7 7" filter="url(#rough)" marker-end="url(#arrow)">'
               f'<animate attributeName="stroke-dashoffset" from="28" to="0" dur="1.1s" repeatCount="indefinite"/></path>')
    svg.append(f'<path id="{pid}" d="{d}" fill="none" stroke="none"/>')

# row labels
svg += [f'<text x="40" y="{R1 - 12}" font-size="12.5" letter-spacing="2" fill="{MUTED}" {FONT}>INGEST</text>',
        f'<text x="{W - 40}" y="{R2 + CH + 30}" text-anchor="end" font-size="12.5" letter-spacing="2" fill="{MUTED}" {FONT}>REFINE · QUERY</text>',
        f'<text x="40" y="{R3 - 12}" font-size="12.5" letter-spacing="2" fill="{MUTED}" {FONT}>SERVE · ASK</text>']

# cards
svg += [card(XS[0], R1, "globe", BLUE, "Sources", ["amazon.eg", "noon.com"], "done"),
        card(XS[1], R1, "robot", BLUE, "Scrapers", ["Selenium + BS4", "1 JSON file per run"], "done"),
        card(XS[2], R1, "folder", BRONZE, "Bronze", ["MinIO · raw JSON", "append-only, by day"], "done"),
        card(XS[3], R1, "spark", "#f0883e", "Spark 4.1", ["clean + validate", "phones + laptops"], "done"),
        card(XS[3], R2, "table", SILVER, "Silver", ["Iceberg tables", "products · run_log"], "done"),
        card(XS[2], R2, "star", GOLD, "Gold", ["star schema", "cross-store matching"], "done"),
        card(XS[1], R2, "terminal", BLUE, "Trino", ["SQL on Iceberg", "one query engine"], "done"),
        card(XS[0], R2, "api", DONE, "FastAPI", ["read-only JSON API", "/api/ask · /api/offers"], "done"),
        card(XS[0], R3, "browser", DONE, "Website", ["React + Vite", "Arabic / English"], "done"),
        card(XS[1], R3, "brain", "#a371f7", "AI assistant", ["NumPy, from scratch", "AR · EN · Franco"], "done"),
        card(XS[2], R3, "chat", "#25d366", "WhatsApp bot", ["Vercel · 24/7", "same model + Gold"], "done"),
        card(XS[3], R3, "phone", BLUE, "Shoppers", ["cheapest store", "for any model, today"], "done")]

# quarantine pill (branch out of Spark)
qx, qy = XS[3] - 236, R1 + CH + 46
svg += [f'<g filter="url(#shadow)"><rect x="{qx}" y="{qy}" width="172" height="44" rx="12" fill="{CARD}" stroke="{RED}" stroke-opacity=".6"/></g>',
        icon("shield", qx + 10, qy + 8, RED),
        f'<text x="{qx + 42}" y="{qy + 19}" font-size="14.5" font-weight="700" fill="{INK}" {FONT}>Quarantine</text>',
        f'<text x="{qx + 42}" y="{qy + 36}" font-size="12.5" fill="{MUTED}" {FONT}>bad rows + reasons</text>']

svg.append(f'<text x="{mid(2) + 52}" y="{R2 + CH + 62}" font-size="12.5" fill="{MUTED}" {FONT}>snapshot.json</text>')

# moving payloads
for pid, kind, colour, dur, begins in flows:
    for b in begins:
        svg.append(f'<g opacity="0">{payload(kind, colour)}'
                   f'<animateMotion dur="{dur}s" begin="{b}s" repeatCount="indefinite" rotate="0"><mpath href="#{pid}"/></animateMotion>'
                   f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.12;.85;1" dur="{dur}s" begin="{b}s" repeatCount="indefinite"/>'
                   f'</g>')

# legend
ly = H - 36
svg += [f'<text x="40" y="{ly + 4}" font-size="14" fill="{MUTED}" {FONT}>Medallion lakehouse on MinIO + Apache Iceberg</text>',
        f'<g transform="translate(520,{ly - 9})">{payload("json", BLUE)}</g>',
        f'<text x="538" y="{ly + 4}" font-size="14" fill="{MUTED}" {FONT}>raw JSON</text>',
        f'<g transform="translate(642,{ly - 9})">{payload("table", SILVER)}</g>',
        f'<text x="662" y="{ly + 4}" font-size="14" fill="{MUTED}" {FONT}>Iceberg rows</text>',
        f'<g transform="translate(790,{ly - 9})">{payload("bad", RED)}</g>',
        f'<text x="806" y="{ly + 4}" font-size="14" fill="{MUTED}" {FONT}>rejected row</text>',
        f'<g transform="translate(942,{ly - 9})">{payload("sql", DONE)}</g>',
        f'<text x="964" y="{ly + 4}" font-size="14" fill="{MUTED}" {FONT}>query result</text>']

svg.append("</svg>")
open(OUT, "w").write("\n".join(svg))
print("wrote", OUT)
