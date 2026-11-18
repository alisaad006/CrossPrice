"""Generate docs/assets/banner.svg: animated header for the README.

Regenerate:  python docs/assets/generate/gen_banner.py docs/assets/banner.svg
"""
import sys

OUT = sys.argv[1]
W, H = 1200, 300
BG1, BG2 = "#0b1020", "#131c36"
INK, MUTED = "#e6ebf5", "#8b97b3"
BLUE, AMBER, GREEN = "#58a6ff", "#e3b341", "#3fb950"
FONT = "font-family=\"'Segoe UI', 'Inter', Helvetica, Arial, sans-serif\""

# two price lines (Amazon-ish blue, Noon-ish amber) on the right side; lower = cheaper
X0, X1, Y0 = 760, 1140, 250
a = [70, 62, 78, 66, 58, 64, 52, 60, 48, 56, 44]
b = [54, 60, 50, 58, 64, 52, 58, 46, 54, 50, 58]
step = (X1 - X0) / (len(a) - 1)
line = lambda ys: "M" + " L".join(f"{X0 + i * step:.1f} {Y0 - y * 2.1:.1f}" for i, y in enumerate(ys))
# cheapest of the two at each point -> where the "best price" marker travels
best = [min(p, q) for p, q in zip(a, b)]
best_path = line(best)

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="CrossPrice - daily price intelligence for Egyptian e-commerce">
<title>CrossPrice</title>
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{BG1}"/><stop offset="1" stop-color="{BG2}"/></linearGradient>
  <radialGradient id="halo" cx=".78" cy=".45" r=".45"><stop offset="0" stop-color="{BLUE}" stop-opacity=".18"/><stop offset="1" stop-color="{BLUE}" stop-opacity="0"/></radialGradient>
  <pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="#1c2540"/></pattern>
  <filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  <filter id="rough"><feTurbulence type="fractalNoise" baseFrequency="0.04" numOctaves="2" seed="3"/><feDisplacementMap in="SourceGraphic" scale="1.8"/></filter>
  <path id="best" d="{best_path}"/>
</defs>
<rect width="{W}" height="{H}" rx="20" fill="url(#bg)"/>
<rect width="{W}" height="{H}" rx="20" fill="url(#dots)"/>
<rect width="{W}" height="{H}" rx="20" fill="url(#halo)"/>

<!-- mark: two overlapping price tags -->
<g transform="translate(64,92)" fill="none" stroke-width="2.4" stroke-linejoin="round">
  <path d="M8 4h30l22 22-30 30L8 34z" stroke="{AMBER}"/>
  <circle cx="20" cy="16" r="3.5" stroke="{AMBER}"/>
  <path d="M28 22h30l22 22-30 30L28 52z" stroke="{BLUE}" fill="{BG1}"/>
  <circle cx="40" cy="34" r="3.5" stroke="{BLUE}"/>
</g>
<text x="160" y="140" font-size="62" font-weight="800" fill="{INK}" {FONT} letter-spacing="-1">Cross<tspan fill="{BLUE}">Price</tspan></text>
<text x="164" y="180" font-size="21" fill="{INK}" fill-opacity=".9" {FONT}>Daily price intelligence for Egyptian e-commerce</text>
<text x="164" y="212" font-size="15" fill="{MUTED}" {FONT}>Amazon.eg  ×  Noon   ·   Bronze → Silver → Gold lakehouse on MinIO + Iceberg</text>

<!-- live badge -->
<g transform="translate(164,234)">
  <rect width="168" height="28" rx="14" fill="{GREEN}" fill-opacity=".12" stroke="{GREEN}" stroke-opacity=".45"/>
  <circle cx="16" cy="14" r="4.5" fill="{GREEN}"><animate attributeName="r" values="4.5;6.5;4.5" dur="1.8s" repeatCount="indefinite"/><animate attributeName="opacity" values="1;.4;1" dur="1.8s" repeatCount="indefinite"/></circle>
  <text x="30" y="19" font-size="13" font-weight="600" fill="{GREEN}" {FONT}>pipeline runs daily</text>
</g>

<!-- price chart -->
<g {FONT} font-size="12">
  <text x="{X0}" y="64" font-size="12" letter-spacing="1.5" fill="{MUTED}">SAME PHONE · TWO STORES · EGP</text>
  <path d="M{X0} 196 H{X1}" stroke="#2a3656" stroke-width="1"/>
  <path d="{line(a)}" fill="none" stroke="{BLUE}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" filter="url(#rough)"
        stroke-dasharray="900" stroke-dashoffset="900">
    <animate attributeName="stroke-dashoffset" values="900;0;0;900" keyTimes="0;.45;.9;1" dur="7s" repeatCount="indefinite"/>
  </path>
  <path d="{line(b)}" fill="none" stroke="{AMBER}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" filter="url(#rough)"
        stroke-dasharray="900" stroke-dashoffset="900">
    <animate attributeName="stroke-dashoffset" values="900;0;0;900" keyTimes="0;.45;.9;1" dur="7s" begin=".4s" repeatCount="indefinite"/>
  </path>
  <g filter="url(#glow)">
    <circle r="6" fill="{GREEN}"/>
    <animateMotion dur="7s" repeatCount="indefinite" keyPoints="0;0;1;1" keyTimes="0;.1;.6;1" calcMode="linear"><mpath href="#best"/></animateMotion>
  </g>
  <circle cx="{X0}" cy="226" r="4" fill="{BLUE}"/><text x="{X0 + 10}" y="230" fill="{MUTED}">amazon.eg</text>
  <circle cx="{X0 + 110}" cy="226" r="4" fill="{AMBER}"/><text x="{X0 + 120}" y="230" fill="{MUTED}">noon</text>
  <circle cx="{X0 + 190}" cy="226" r="4" fill="{GREEN}"/><text x="{X0 + 200}" y="230" fill="{MUTED}">best price today</text>
</g>
</svg>'''
open(OUT, "w").write(svg)
print("wrote", OUT)
