"""Generate docs/assets/assistant.svg: how the CrossPrice assistant reads a question (README diagram).

Regenerate:  python docs/assets/generate/gen_assistant.py docs/assets/assistant.svg

Same look as data-flow.svg. Pure SVG + SMIL (no JavaScript), so GitHub renders the motion.
"""
import sys

OUT = sys.argv[1]
W, H = 1200, 520

BG, CARD, EDGE = "#0b1020", "#121a2e", "#2a3656"
INK, MUTED, LINE = "#e6ebf5", "#8b97b3", "#5b6b94"
BLUE, PURPLE, GOLD, GREEN, WA = "#58a6ff", "#a371f7", "#e3b341", "#3fb950", "#25d366"
FONT = "font-family=\"'Segoe UI', 'Inter', Helvetica, Arial, sans-serif\""


def icon(kind, x, y, color):
    s = f'stroke="{color}" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"'
    g = f'<g transform="translate({x},{y})" {s}>'
    if kind == "chat":
        g += '<path d="M4 5h16a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H10l-5 4v-4H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z"/><path d="M8 10h8M8 13h5"/>'
    elif kind == "broom":
        g += '<path d="M4 20l9-9M13 11l3-7 4 4-7 3zM4 20c0-3 1-5 3-6l3 3c-1 2-3 3-6 3z"/>'
    elif kind == "brain":
        g += ('<circle cx="12" cy="12" r="2.2"/><circle cx="5" cy="6" r="1.8"/><circle cx="19" cy="6" r="1.8"/>'
              '<circle cx="5" cy="18" r="1.8"/><circle cx="19" cy="18" r="1.8"/>'
              '<path d="M6.5 7.2l3.8 3.3M17.5 7.2l-3.8 3.3M6.5 16.8l3.8-3.3M17.5 16.8l-3.8-3.3"/>')
    elif kind == "star":
        g += '<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z"/>'
    elif kind == "browser":
        g += ('<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 8.5h18"/>'
              '<circle cx="6" cy="6.3" r=".6"/><circle cx="8.3" cy="6.3" r=".6"/><path d="M7 13h10M7 16h6"/>')
    return g + "</g>"


def box(x, y, w, h, accent, kind, title, lines, size=14):
    out = ['<g filter="url(#shadow)">',
           f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{CARD}" stroke="{EDGE}" stroke-width="1.2"/>',
           f'<rect x="{x}" y="{y}" width="4" height="{h}" rx="2" fill="{accent}"/></g>',
           icon(kind, x + 16, y + 14, accent),
           f'<text x="{x + 48}" y="{y + 32}" font-size="17" font-weight="700" fill="{INK}" {FONT}>{title}</text>']
    for i, line in enumerate(lines):
        out.append(f'<text x="{x + 16}" y="{y + 58 + i * 19}" font-size="{size}" fill="{MUTED}" {FONT}>{line}</text>')
    return "\n".join(out)


def net(x, y, w, color, title, n, tags):
    """A small ensemble card: title, n stacked network chips, the labels it outputs."""
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="86" rx="12" fill="{CARD}" stroke="{color}" stroke-opacity=".55"/>',
           f'<text x="{x + 14}" y="{y + 24}" font-size="15" font-weight="700" fill="{INK}" {FONT}>{title}</text>',
           f'<text x="{x + w - 14}" y="{y + 24}" text-anchor="end" font-size="12" fill="{color}" {FONT}>{n} networks, averaged</text>']
    for i in range(n):   # stacked chips, pulsing one after another
        cx = x + 16 + i * 14
        out.append(f'<rect x="{cx}" y="{y + 36}" width="10" height="16" rx="3" fill="{color}" fill-opacity=".25" stroke="{color}">'
                   f'<animate attributeName="fill-opacity" values=".15;.8;.15" dur="1.8s" begin="{i * .25}s" repeatCount="indefinite"/></rect>')
    out.append(f'<text x="{x + 16}" y="{y + 72}" font-size="12.5" fill="{MUTED}" {FONT}>{tags}</text>')
    return "\n".join(out)


def bubble(x, y, w, text, color, rtl=False):
    anchor = 'text-anchor="middle"' if rtl else ""      # middle: the same in every bidi renderer
    tx = x + w / 2 if rtl else x + 12
    return (f'<rect x="{x}" y="{y}" width="{w}" height="30" rx="15" fill="{color}" fill-opacity=".14" stroke="{color}" stroke-opacity=".5"/>'
            f'<text x="{tx}" y="{y + 20}" font-size="13.5" fill="{INK}" {anchor} {FONT}>{text}</text>')


def flow(pid, d, color, begins, dur=2.4):
    out = [f'<path d="{d}" fill="none" stroke="{LINE}" stroke-width="2" stroke-linecap="round" stroke-dasharray="7 7" '
           f'filter="url(#rough)" marker-end="url(#arrow)"><animate attributeName="stroke-dashoffset" from="28" to="0" '
           f'dur="1.1s" repeatCount="indefinite"/></path>',
           f'<path id="{pid}" d="{d}" fill="none" stroke="none"/>']
    for b in begins:
        out.append(f'<g opacity="0" filter="url(#glow)"><circle r="5" fill="{color}"/>'
                   f'<animateMotion dur="{dur}s" begin="{b}s" repeatCount="indefinite"><mpath href="#{pid}"/></animateMotion>'
                   f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.12;.85;1" dur="{dur}s" begin="{b}s" repeatCount="indefinite"/></g>')
    return "\n".join(out)


svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
       f'aria-label="CrossPrice assistant: question, normalise, domain, intent and slot networks, answer from Gold, website and WhatsApp">',
       '<title>CrossPrice assistant</title>',
       '<defs>',
       '<filter id="rough" x="-5%" y="-20%" width="110%" height="140%"><feTurbulence type="fractalNoise" baseFrequency="0.035" '
       'numOctaves="2" seed="7"/><feDisplacementMap in="SourceGraphic" scale="4.2"/></filter>',
       '<filter id="glow" x="-80%" y="-80%" width="260%" height="260%"><feGaussianBlur stdDeviation="2.4" result="b"/>'
       '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>',
       '<filter id="shadow" x="-10%" y="-10%" width="120%" height="130%"><feDropShadow dx="0" dy="6" stdDeviation="8" '
       'flood-color="#000" flood-opacity=".35"/></filter>',
       '<pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="#1c2540"/></pattern>',
       f'<marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
       f'<path d="M0 1L9 5L0 9" fill="none" stroke="{LINE}" stroke-width="1.6" stroke-linecap="round"/></marker>',
       '</defs>',
       f'<rect width="{W}" height="{H}" rx="20" fill="{BG}"/>',
       f'<rect width="{W}" height="{H}" rx="20" fill="url(#dots)"/>',
       f'<text x="40" y="50" font-size="12.5" letter-spacing="2" fill="{MUTED}" {FONT}>AI ASSISTANT · TRAINED FROM SCRATCH IN NUMPY · NO OUTSIDE AI SERVICE</text>']

# column 1: the question
svg.append(box(40, 74, 236, 210, BLUE, "chat", "Question", []))
svg += [bubble(56, 122, 204, "أرخص ايفون 16 برو 256", BLUE, rtl=True),
        bubble(56, 162, 204, "gaming laptop under 50k", BLUE),
        bubble(56, 202, 204, "amazon wala noon s25?", BLUE),
        f'<text x="56" y="262" font-size="12.5" fill="{MUTED}" {FONT}>Arabic · English · Franco</text>']

# column 2: normalise
svg.append(box(316, 74, 226, 210, "#f0883e", "broom", "Normalise", ["١٢٣ → 123", "15promax → 15 pro max", "iphone17 → iphone 17", "typos → character n-grams"], 13.5))

# column 3: three ensembles
NX, NW = 582, 300
svg += [net(NX, 74, NW, PURPLE, "Domain", 3, "phones  ·  laptops"),
        net(NX, 172, NW, PURPLE, "Intent", 5, "cheapest · price · compare · history · …"),
        net(NX, 270, NW, PURPLE, "Slots", 5, "MODEL · STORAGE · CPU · GPU · RAM · …")]

# column 4: answer from Gold
svg.append(box(922, 74, 238, 128, GOLD, "star", "Answer from Gold", ["serving tables only", "every price is real, today"], 13.5))
svg.append(box(922, 230, 238, 126, GREEN, "browser", "Website + WhatsApp", ["/api/ask · Ask page", "WhatsApp bot on Vercel"], 13.5))

# connectors
svg += [flow("a1", f"M282 179 C 296 165, 302 193, 310 179", BLUE, [0, 1.2], 1.6),
        flow("a2", f"M548 179 C 560 140, 562 120, 576 117", "#f0883e", [0.3]),
        flow("a3", f"M548 179 C 560 182, 564 214, 576 215", "#f0883e", [0.7]),
        flow("a4", f"M548 179 C 560 230, 562 306, 576 313", "#f0883e", [1.1]),
        flow("a5", f"M888 215 C 900 190, 904 150, 916 138", PURPLE, [0.5, 1.7]),
        flow("a6", f"M1041 206 L1041 224", GOLD, [0.9], 1.2)]

# the networks inside (one line)
svg.append(f'<text x="{NX}" y="384" font-size="12.5" fill="{MUTED}" {FONT}>each net: words + char n-grams → embedding (48) → hidden (64, ReLU) → softmax</text>')

# stats strip
stats = [("100,000", "training questions"), ("99.96 %", "intent accuracy"), ("99.87 %", "slot F1"),
         ("100 %", "laptop test set"), ("~15 min", "training on one CPU")]
SW = (W - 80 - 4 * 16) / 5
for i, (big, small) in enumerate(stats):
    x = 40 + i * (SW + 16)
    svg += [f'<rect x="{x:.0f}" y="410" width="{SW:.0f}" height="78" rx="12" fill="{CARD}" stroke="{EDGE}"/>',
            f'<text x="{x + SW / 2:.0f}" y="446" text-anchor="middle" font-size="24" font-weight="800" fill="{INK}" {FONT}>{big}</text>',
            f'<text x="{x + SW / 2:.0f}" y="472" text-anchor="middle" font-size="13" fill="{MUTED}" {FONT}>{small}</text>']

svg.append("</svg>")
open(OUT, "w", encoding="utf-8").write("\n".join(svg))
print("wrote", OUT)
