"""Generate the animated SVGs in assets/.

GitHub shows SVGs as plain images: no JavaScript, no external fonts. So every 3D
position is precomputed into SMIL keyframes, and fonts are subset and embedded.

    pip install -r scripts/requirements.txt
    python scripts/build_svgs.py

Years of experience depend on today's date; .github/workflows/update-hero.yml
reruns this every month.
"""
import base64
import io
import math
import random
import urllib.request
from datetime import date
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ASSETS = Path(__file__).resolve().parent.parent / "assets"
CDN = "https://cdn.jsdelivr.net/npm/@fontsource/"
FONT_URLS = {
    "b": CDN + "manrope@6.0.1/files/manrope-latin-800-normal.woff2",
    "s": CDN + "manrope@6.0.1/files/manrope-latin-700-normal.woff2",
    "m": CDN + "manrope@6.0.1/files/manrope-latin-500-normal.woff2",
    "c": CDN + "jetbrains-mono@6.0.3/files/jetbrains-mono-latin-500-normal.woff2",
}
FONT_DATA = {k: urllib.request.urlopen(u).read() for k, u in FONT_URLS.items()}
FONTS = {k: TTFont(io.BytesIO(d)) for k, d in FONT_DATA.items()}

SWE_SINCE = date(2025, 9, 1)

INK, MUTED, LINE = "#0B1B33", "#5B6B82", "#DCE4EE"
BLUE, TEAL, AMBER = "#0B63F6", "#0D9488", "#E07A10"


def fmt(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def width(s, font, size):
    f = FONTS[font]
    cmap, hmtx = f.getBestCmap(), f["hmtx"]
    return sum(hmtx[cmap[ord(c)]][0] for c in s) * size / f["head"].unitsPerEm


class Svg:
    def __init__(self, w, h, title, desc):
        self.w, self.h, self.title, self.desc = w, h, title, desc
        self.out, self.used = [], {}

    def add(self, s):
        self.out.append(s)

    def text(self, x, y, s, font, size, fill, extra=""):
        self.used.setdefault(font, set()).update(s)
        self.add(f'<text class="{font}" x="{fmt(x)}" y="{fmt(y)}" font-size="{size}" '
                 f'fill="{fill}" {extra}>{esc(s)}</text>')

    def style(self):
        css = ""
        for k, chars in self.used.items():
            f = TTFont(io.BytesIO(FONT_DATA[k]), recalcTimestamp=False)  # same input, same file
            opt = subset.Options()
            opt.flavor = "woff2"
            opt.layout_features = ["kern"]
            sub = subset.Subsetter(opt)
            sub.populate(text="".join(sorted(chars)))
            sub.subset(f)
            f.flavor = "woff2"
            buf = io.BytesIO()
            f.save(buf)
            data = base64.b64encode(buf.getvalue()).decode()
            fallback = "Menlo,Consolas,monospace" if k == "c" else "'Segoe UI',Helvetica,Arial,sans-serif"
            css += (f"@font-face{{font-family:F{k};src:url(data:font/woff2;base64,{data}) format('woff2')}}"
                    f".{k}{{font-family:F{k},{fallback}}}")
        return f"<style>{css}</style>"

    def save(self, name):
        doc = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
               f'viewBox="0 0 {self.w} {self.h}" role="img" aria-labelledby="t d">'
               f'<title id="t">{esc(self.title)}</title><desc id="d">{esc(self.desc)}</desc>'
               + self.style() + "".join(self.out) + "</svg>")
        (ASSETS / name).write_text(doc)
        print(f"{name}: {len(doc) // 1024} KB")


def anim(attr, values, dur, extra=""):
    return (f'<animate attributeName="{attr}" values="{";".join(map(fmt, values))}" '
            f'dur="{dur}s" repeatCount="indefinite" {extra}/>')


def fade_in(svg, delay):
    """Open a group that slides up into place once; visible as-is without SMIL."""
    t0, t1 = fmt_t(delay / 1.6), fmt_t(delay / 1.6 + .4)
    svg.add(f'<g><animate attributeName="opacity" values="0;0;1;1" keyTimes="0;{t0};{t1};1" dur="1.6s"/>'
            f'<animateTransform attributeName="transform" type="translate" values="0 14;0 14;0 0;0 0" '
            f'keyTimes="0;{t0};{t1};1" dur="1.6s" calcMode="spline" '
            f'keySplines="0 0 1 1;0.2 0.8 0.2 1;0 0 1 1"/>')


def fmt_t(v):
    return f"{v:.4f}"


def card(svg):
    svg.add(f'<rect x="1" y="1" width="{svg.w - 2}" height="{svg.h - 2}" rx="26" fill="#fff" '
            f'stroke="{LINE}" stroke-width="1.5"/>')


# ---------------------------------------------------------------- hero

def globe(svg, cx, cy, R, dur=36, frames=48):
    # name, longitude, latitude, colour
    labels = [("Java", 0, 22, BLUE), ("Redis", 45, -24, TEAL), ("Kafka", 90, 42, TEAL),
              ("MySQL", 135, -12, TEAL), ("Python", 180, 20, BLUE), ("RAG", 225, -38, AMBER),
              ("Claude Code", 270, 36, AMBER), ("NoSQL", 315, -14, TEAL)]
    tilt = math.radians(16)

    def unit(lon, lat):
        lon, lat = math.radians(lon), math.radians(lat)
        return math.cos(lat) * math.sin(lon), math.sin(lat), math.cos(lat) * math.cos(lon)

    def project(p, turn):
        """Screen x, y and depth (-1 back .. 1 front) after `turn` of a full rotation."""
        a = 2 * math.pi * turn
        x = p[0] * math.cos(a) + p[2] * math.sin(a)
        z = -p[0] * math.sin(a) + p[2] * math.cos(a)
        y, z = p[1] * math.cos(tilt) - z * math.sin(tilt), p[1] * math.sin(tilt) + z * math.cos(tilt)
        k = 1 + .08 * z
        return cx + R * x * k, cy - R * y * k, z

    n = 46
    pts = []
    for i in range(n):
        y = 1 - 2 * (i + .5) / n
        a = i * math.pi * (3 - math.sqrt(5))
        r = math.sqrt(1 - y * y)
        pts.append((r * math.cos(a), y, r * math.sin(a)))
    anchors = {}
    for name, lon, lat, col in labels:
        u = unit(lon, lat)
        i = min((i for i in range(n) if i not in anchors), key=lambda i: math.dist(pts[i], u))
        pts[i] = u
        anchors[i] = (name, col)
    colour = [anchors[min(anchors, key=lambda a: math.dist(pts[a], p))][1] for p in pts]

    near = {i: sorted((j for j in range(n) if j != i), key=lambda j: math.dist(pts[i], pts[j]))[:4]
            for i in range(n)}
    edges = sorted({tuple(sorted((i, j))) for i in near for j in near[i][:3]})
    links = {i: [b if a == i else a for a, b in edges if i in (a, b)] for i in range(n)}

    turns = [f / frames for f in range(frames + 1)]
    proj = [[project(p, t) for t in turns] for p in pts]

    for a, b in edges:
        A, B = proj[a], proj[b]
        op = [.12 + .38 * ((p[2] + q[2]) / 2 + 1) / 2 for p, q in zip(A, B)]
        svg.add(f'<line x1="{fmt(A[0][0])}" y1="{fmt(A[0][1])}" x2="{fmt(B[0][0])}" y2="{fmt(B[0][1])}" '
                f'stroke="{colour[a]}" stroke-width="1.1" opacity="{op[0]:.2f}">'
                + anim("x1", [p[0] for p in A], dur) + anim("y1", [p[1] for p in A], dur)
                + anim("x2", [p[0] for p in B], dur) + anim("y2", [p[1] for p in B], dur)
                + f'<animate attributeName="opacity" values="{";".join(f"{o:.2f}" for o in op)}" '
                  f'dur="{dur}s" repeatCount="indefinite"/></line>')

    for i in range(n):
        P = proj[i]
        base = 5.2 if i in anchors else 3
        rad = [base * (1 + .35 * p[2]) for p in P]
        op = [.25 + .75 * (p[2] + 1) / 2 for p in P]
        svg.add(f'<circle cx="{fmt(P[0][0])}" cy="{fmt(P[0][1])}" r="{fmt(rad[0])}" fill="{colour[i]}" '
                f'opacity="{op[0]:.2f}">' + anim("cx", [p[0] for p in P], dur)
                + anim("cy", [p[1] for p in P], dur) + anim("r", rad, dur)
                + f'<animate attributeName="opacity" values="{";".join(f"{o:.2f}" for o in op)}" '
                  f'dur="{dur}s" repeatCount="indefinite"/></circle>')

    # Events hopping from node to node, starting and ending at the same node so the loop is seamless.
    rng = random.Random(7)
    hops, steps = 24, 6
    for start in list(anchors)[:7]:
        while True:
            path = [start]
            while len(path) <= hops:
                options = [j for j in links[path[-1]] if len(path) < 2 or j != path[-2]]
                path.append(rng.choice(options or links[path[-1]]))
            if path[-1] == start:
                break
        pos = []
        for s in range(hops * steps + 1):
            h, k = divmod(s, steps)
            a, b = pts[path[h]], pts[path[min(h + 1, hops)]]
            f = k / steps
            pos.append(project([u + (v - u) * f for u, v in zip(a, b)], s / (hops * steps)))
        op = [max(.1, min(1, .55 + .8 * p[2])) for p in pos]
        svg.add(f'<circle cx="{fmt(pos[0][0])}" cy="{fmt(pos[0][1])}" r="3.6" fill="#fff" '
                f'stroke="{AMBER}" stroke-width="2.4" opacity="{op[0]:.2f}">'
                + anim("cx", [p[0] for p in pos], dur) + anim("cy", [p[1] for p in pos], dur)
                + f'<animate attributeName="opacity" values="{";".join(f"{o:.2f}" for o in op)}" '
                  f'dur="{dur}s" repeatCount="indefinite"/></circle>')

    for i, (name, col) in anchors.items():
        P = proj[i]
        w = width(name, "s", 15) + 24
        op = [max(.0, min(1, .45 + 1.3 * p[2])) for p in P]
        svg.add(f'<g transform="translate({fmt(P[0][0])} {fmt(P[0][1])})" opacity="{op[0]:.2f}">'
                f'<animateTransform attributeName="transform" type="translate" '
                f'values="{";".join(fmt(p[0]) + " " + fmt(p[1]) for p in P)}" dur="{dur}s" repeatCount="indefinite"/>'
                f'<animate attributeName="opacity" values="{";".join(f"{o:.2f}" for o in op)}" '
                f'dur="{dur}s" repeatCount="indefinite"/>'
                f'<rect x="{fmt(-w / 2)}" y="-40" width="{fmt(w)}" height="27" rx="13.5" fill="#fff" '
                f'stroke="{col}" stroke-width="1.5"/>')
        svg.text(0, -21.3, name, "s", 15, INK, 'text-anchor="middle"')
        svg.add("</g>")


def typing(svg, x, y, size, lines):
    """Type each line, hold it, delete it, move to the next. Falls back to the first line."""
    cw = width("0", "c", size)
    events, t = [], 0.0          # (time, line index, chars shown)
    for i, s in enumerate(lines):
        for c in range(len(s) + 1):
            events.append((t, i, c))
            t += .055
        t += 2.6
        for c in range(len(s) - 1, -1, -2):
            events.append((t, i, c))
            t += .03
        events.append((t, i, 0))
        t += .35
    total = round(t, 2)
    svg.text(x, y, ">", "c", size, BLUE)
    x0 = x + 2 * cw
    for i, s in enumerate(lines):
        vals, times = [0], [0.0]
        for tt, k, c in events:
            if k == i and tt > 0:
                vals.append(c * cw + (1 if c else 0))
                times.append(tt / total)
        full = len(s) * cw + 1 if i == 0 else 0
        svg.add(f'<clipPath id="ty{i}"><rect x="{fmt(x0)}" y="{y - size}" width="{fmt(full)}" height="{size * 1.5}">'
                f'<animate attributeName="width" values="{";".join(map(fmt, vals))}" '
                f'keyTimes="{";".join(map(fmt_t, times))}" dur="{total}s" calcMode="discrete" '
                f'repeatCount="indefinite"/></rect></clipPath><g clip-path="url(#ty{i})">')
        svg.text(x0, y, s, "c", size, INK, 'xml:space="preserve"')
        svg.add("</g>")
    svg.add(f'<rect x="{fmt(x0 + len(lines[0]) * cw + 3)}" y="{y - size + 3}" width="2.5" height="{size}" fill="{BLUE}">'
            f'<animate attributeName="x" values="{";".join(fmt(x0 + c * cw + 3) for _, _, c in events)}" '
            f'keyTimes="{";".join(fmt_t(tt / total) for tt, _, _ in events)}" dur="{total}s" '
            f'calcMode="discrete" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="1;0" dur="1s" calcMode="discrete" repeatCount="indefinite"/></rect>')


def full_years(start, today):
    return today.year - start.year - ((today.month, today.day) < (start.month, start.day))


def hero():
    svg = Svg(1200, 440, "Hi, I'm Minh Hieu, Backend Engineer and Researcher",
              "An introduction next to a rotating 3D globe of backend and AI tools, with events hopping between them.")
    svg.add('<defs><radialGradient id="glow"><stop offset="0" stop-color="#E6F0FF"/>'
            '<stop offset=".65" stop-color="#F1FAF9" stop-opacity=".8"/>'
            '<stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient></defs>')
    card(svg)
    svg.add('<circle cx="935" cy="226" r="212" fill="url(#glow)"/>')

    fade_in(svg, .05)
    role = "Backend Engineer & Researcher"
    svg.add(f'<rect x="64" y="50" width="{fmt(width(role, "s", 15) + 46)}" height="32" rx="16" fill="#E8F1FF"/>'
            f'<circle cx="81" cy="66" r="4.5" fill="{TEAL}"/>'
            f'<circle cx="81" cy="66" r="4.5" fill="none" stroke="{TEAL}" stroke-width="1.5">'
            + anim("r", [4.5, 11], 1.8) + anim("opacity", [.9, 0], 1.8) + "</circle>")
    svg.text(95, 71.3, role, "s", 15, BLUE)
    svg.add("</g>")

    fade_in(svg, .18)
    svg.text(62, 148, "Hi, I'm Minh Hieu", "b", 58, INK, 'letter-spacing="-1"')
    svg.text(64, 186, "Software Engineer at Zalo, M.Sc. student in Computer Science", "m", 19, MUTED)
    svg.add("</g>")

    fade_in(svg, .31)
    typing(svg, 64, 242, 20, [
        "building event-driven backend systems",
        "researching information retrieval and RAG",
        "working with Java, Kafka and Redis",
        "bringing LLMs into everyday engineering",
    ])
    svg.add("</g>")

    fade_in(svg, .44)
    svg.add(f'<line x1="64" y1="284" x2="652" y2="284" stroke="{LINE}" stroke-width="1.5"/>')
    stats = [(64, f"{full_years(SWE_SINCE, date.today())}+ YoE", "Software Engineer", ""),
             (270, "9.18 / 10", "GPA, B.Sc. in IT at UIT", "top 3 of my major"),
             (488, "M.Sc.", "Computer Science", "at HCMUS, in progress")]
    for x, big, a, b in stats:
        svg.text(x, 335, big, "b", 34, INK, 'letter-spacing="-.5"')
        svg.text(x, 363, a, "m", 15, MUTED)
        svg.text(x, 383, b, "m", 15, MUTED)
    svg.add("</g>")

    globe(svg, 935, 232, 158)
    svg.save("hero.svg")


# ---------------------------------------------------------------- contact buttons

def button(name, label, icon):
    w = math.ceil(width(label, "s", 16) + 62)
    svg = Svg(w, 40, label, f"{label} button")
    svg.add(f'<rect x=".75" y=".75" width="{w - 1.5}" height="38.5" rx="10" fill="#fff" stroke="#CBD5E1" stroke-width="1.5"/>{icon}')
    svg.text(45, 25.6, label, "s", 16, INK)
    svg.save(name)


if __name__ == "__main__":
    ASSETS.mkdir(exist_ok=True)
    hero()
    button("contact-portfolio.svg", "Portfolio",
           f'<g fill="none" stroke="{TEAL}" stroke-width="2" stroke-linecap="round">'
           '<circle cx="24" cy="20" r="9.5"/><ellipse cx="24" cy="20" rx="4" ry="9.5"/><path d="M14.5 20h19"/></g>')
    button("contact-linkedin.svg", "LinkedIn",
           '<rect x="14" y="10" width="20" height="20" rx="3.5" fill="#0A66C2"/>'
           '<g fill="#fff"><circle cx="18.9" cy="15" r="1.6"/><rect x="17.5" y="17.8" width="2.8" height="8.7"/>'
           '<path d="M22 17.8h2.7v1.2c.5-.8 1.4-1.4 2.7-1.4 2.4 0 3.3 1.5 3.3 3.9v5h-2.8v-4.5c0-1.2-.3-2-1.4-2-1.2 0-1.7.8-1.7 2.1v4.4H22z"/></g>')
    button("contact-gmail.svg", "Gmail",
           f'<g fill="none" stroke="{BLUE}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round">'
           '<rect x="14" y="12" width="20" height="16" rx="3"/><path d="M15 14.5l9 7 9-7"/></g>')
