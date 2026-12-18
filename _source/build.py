"""Brand media kit generator.

    python build.py            # rebuild everything into ../<brand>/

Every logo is pure vector (text converted to outlines), then rendered to
PNG / JPG / PDF / ICO with rsvg-convert + ImageMagick."""
import base64, json, math, os, shutil, subprocess, sys

sys.path.insert(0, os.path.dirname(__file__))
from textpath import text_path, cap_height  # noqa: E402

SRC = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(SRC)


# --------------------------------------------------------------------------
# tiny layout engine
# --------------------------------------------------------------------------
class Art:
    """An SVG fragment with a layout box and an ink box (x0, y0, x1, y1)."""

    def __init__(self, body, box, ink=None, defs=""):
        self.body, self.box, self.ink, self.defs = body, tuple(box), tuple(ink or box), defs

    w = property(lambda s: s.box[2] - s.box[0])
    h = property(lambda s: s.box[3] - s.box[1])

    def at(self, x, y, scale=1.0):
        """Scale, then move so the layout box's top-left sits at (x, y)."""
        tx, ty = x - self.box[0] * scale, y - self.box[1] * scale
        f = lambda b: (b[0] * scale + tx, b[1] * scale + ty, b[2] * scale + tx, b[3] * scale + ty)
        body = f'<g transform="translate({tx:.3f},{ty:.3f}) scale({scale:.6f})">{self.body}</g>'
        return Art(body, f(self.box), f(self.ink), self.defs)

    def height_to(self, h, x=0, y=0):
        return self.at(x, y, h / self.h)


def group(*arts):
    arts = [a for a in arts if a]
    u = lambda bs: (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))
    defs = []
    for a in arts:
        if a.defs and a.defs not in defs:
            defs.append(a.defs)
    return Art("".join(a.body for a in arts), u([a.box for a in arts]), u([a.ink for a in arts]), "".join(defs))


def text_art(text, font, cap, fill, tracking=0.0, axes=None):
    """Outlined text whose capital height is `cap` units; layout box = cap top..baseline."""
    size = cap / cap_height(font, 1.0, axes)
    r = text_path(text, font, size, tracking=tracking, axes=axes)
    x0, y0, x1, y1 = r["bbox"]
    return Art(f'<path fill="{fill}" d="{r["d"]}"/>', (x0, -cap, x1, 0), (x0, y0, x1, y1))


def runs_art(runs, font, cap, tracking=0.0, axes=None):
    """Several differently coloured runs on one line, e.g. Apex|PetroPro."""
    size = cap / cap_height(font, 1.0, axes)
    x, parts, inks = 0.0, [], []
    for text, fill in runs:
        r = text_path(text, font, size, x=x, tracking=tracking, axes=axes)
        parts.append(f'<path fill="{fill}" d="{r["d"]}"/>')
        inks.append(r["bbox"])
        x += r["width"] + tracking * size
    ink = (min(b[0] for b in inks), min(b[1] for b in inks), max(b[2] for b in inks), max(b[3] for b in inks))
    return Art("".join(parts), (ink[0], -cap, ink[2], 0), ink)


def svg_doc(art, pad=0.04, bg=None, size=None, extra_defs=""):
    x0, y0, x1, y1 = art.ink if size is None else (0, 0, size[0], size[1])
    if size is None:
        p = pad * max(min(x1 - x0, y1 - y0), 1)
        x0, y0, x1, y1 = x0 - p, y0 - p, x1 + p, y1 + p
    w, h = x1 - x0, y1 - y0
    bgr = f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{bg}"/>' if bg else ""
    defs = art.defs + extra_defs
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'viewBox="{x0:.2f} {y0:.2f} {w:.2f} {h:.2f}" width="{w:.0f}" height="{h:.0f}">'
            f'{"<defs>" + defs + "</defs>" if defs else ""}{bgr}{art.body}</svg>\n')


def lin(id_, stops, x1=0, y1=0, x2=0, y2=1):
    s = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops)
    return f'<linearGradient id="{id_}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">{s}</linearGradient>'


# --------------------------------------------------------------------------
# brands
# --------------------------------------------------------------------------
MONO = {"black": "#000000", "white": "#FFFFFF"}


class ApexPetroPro:
    slug, name = "apexpetropro", "ApexPetroPro"
    variants = ["colour", "reverse", "flat", "black", "white"]
    tagline = "PETROL STATION MANAGEMENT"
    hero = {"bg": "#0B1F3A", "variant": "reverse"}
    tile = {"bg": "#FFFFFF", "variant": "colour"}
    light_bg, dark_bg = "#FFFFFF", "#0B1F3A"
    palette = [("Navy", "#0B1F3A", "Wordmark “Apex”, dark backgrounds"),
               ("Blue", "#136399", "Mark, links, primary UI"),
               ("Sky blue", "#2F80C8", "Mark highlight, charts"),
               ("Flame orange", "#F29926", "Mark flame, “PetroPro” on dark"),
               ("Deep orange", "#D9771A", "Wordmark “PetroPro” on light"),
               ("Ice", "#EEF6FD", "Light panels")]
    fonts = [("Inter ExtraBold (800)", "Wordmark", "https://fonts.google.com/specimen/Inter"),
             ("Inter 400–700", "Headings, body, UI", "https://fonts.google.com/specimen/Inter")]
    story = ("The flame-A mark existed already (559×600 raster). It has been re-drawn as a "
             "crisp vector outline; the full-colour version keeps the original blended "
             "blue→orange shading inside that vector edge, and a pure two-colour “flat” "
             "version is included for print, embroidery and vinyl cutting.")

    def __init__(self):
        d = os.path.join(SRC, "apex-trace")
        self.p = json.load(open(os.path.join(d, "paths.json")))
        self.fill64 = base64.b64encode(open(os.path.join(d, "fill.jpg"), "rb").read()).decode()

    def mark(self, v):
        W, H = self.p["size"]
        T = self.p["transform"]
        sil = lambda attrs: f'<path transform="{T}" {attrs} d="{self.p["sil"]}"/>'
        org = lambda attrs: f'<path transform="{T}" {attrs} d="{self.p["orange"]}"/>'
        box = (0, 0, W, H)
        if v in MONO:
            return Art(sil(f'fill="{MONO[v]}"'), box)
        if v == "colour":
            cid = "apx-sil-c"
            defs = f'<clipPath id="{cid}">{sil("")}</clipPath>'
            body = (f'<image clip-path="url(#{cid})" x="0" y="0" width="{W}" height="{H}" '
                    f'preserveAspectRatio="none" xlink:href="data:image/jpeg;base64,{self.fill64}"/>')
            return Art(body, box, defs=defs)
        go = lin(f"apx-o-{v}", [(0, "#F6A936"), (0.55, "#EC8D24"), (1, "#D9771A")], 0.6, 0, 0.35, 1)
        cl = f'<clipPath id="apx-oc-{v}">{org("")}</clipPath>'
        orange = f'<rect width="{W}" height="{H}" fill="url(#apx-o-{v})" clip-path="url(#apx-oc-{v})"/>'
        if v == "flat":
            gb = lin("apx-b-flat", [(0, "#2E7EC4"), (0.5, "#1366A8"), (1, "#063F74")], 0.8, 0.25, 0, 1)
            cb = f'<clipPath id="apx-bc-flat">{sil("")}</clipPath>'
            blue = f'<rect width="{W}" height="{H}" fill="url(#apx-b-flat)" clip-path="url(#apx-bc-flat)"/>'
            return Art(blue + orange, box, defs=gb + go + cb + cl)
        # reverse: white body, orange flame, for dark backgrounds
        return Art(sil('fill="#FFFFFF"') + orange, box, defs=go + cl)

    def name_art(self, v, cap):
        a, b = {"colour": ("#0B1F3A", "#D9771A"), "flat": ("#0B1F3A", "#D9771A"),
                "reverse": ("#FFFFFF", "#F29926")}.get(v, (MONO.get(v), MONO.get(v)))
        return runs_art([("Apex", a), ("PetroPro", b)], "Inter", cap, tracking=-0.02,
                        axes={"wght": 800, "opsz": 32})

    def sub_art(self, v, cap, tagline=False):
        if not tagline:
            return None
        c = {"reverse": "#9CC3E6"}.get(v, MONO.get(v, "#136399"))
        return text_art(self.tagline, "Inter", cap, c, tracking=0.2, axes={"wght": 600, "opsz": 14})


class Prajura:
    slug, name = "prajura", "Prajura Consultancy Services"
    variants = ["colour", "reverse", "black", "white"]
    tagline = None
    hero = {"bg": "#FAF8F3", "variant": "colour"}
    tile = {"bg": "#102542", "variant": "reverse"}
    light_bg, dark_bg = "#FAF8F3", "#102542"
    palette = [("Navy", "#102542", "Primary brand colour, P stem"),
               ("Deep navy", "#0C1C33", "Dark sections"),
               ("Gold", "#AE863A", "P bowl, accents"),
               ("Light gold", "#C7A04A", "Gold on dark backgrounds"),
               ("Dark gold", "#8F6E2C", "“CONSULTANCY SERVICES” on light"),
               ("Ivory", "#FAF8F3", "Page background")]
    extra_palette = [("CA & Compliance", "#1C6B57"), ("Technology", "#3B4ED8"), ("Business Consulting", "#B5712A")]
    fonts = [("Fraunces SemiBold (600)", "Wordmark “Prajura”, display headings", "https://fonts.google.com/specimen/Fraunces"),
             ("Inter SemiBold (600), letter-spaced caps", "“CONSULTANCY SERVICES”, body, UI", "https://fonts.google.com/specimen/Inter")]
    story = ("No logo file existed — the website drew a plain “P” tile in CSS. New mark: a "
             "geometric “P” — a navy stem for trust and a gold bowl for value, with a clean "
             "gap between them; the three-part build nods to the group’s three verticals "
             "(CA & Compliance, Technology, Business Consulting). Colours and fonts are the "
             "website’s own “Ivory Authority” theme.")

    def mark(self, v):
        stem_c, bowl_c, defs = None, None, ""
        if v == "colour":
            defs = (lin("pj-s", [(0, "#1C3A63"), (1, "#102542")]) +
                    lin("pj-b", [(0, "#C7A04A"), (0.55, "#AE863A"), (1, "#8F6E2C")], 0, 0, 1, 1))
            stem_c, bowl_c = "url(#pj-s)", "url(#pj-b)"
        elif v == "reverse":
            defs = lin("pj-br", [(0, "#E2C27A"), (1, "#C7A04A")], 0, 0, 1, 1)
            stem_c, bowl_c = "#FFFFFF", "url(#pj-br)"
        else:
            stem_c = bowl_c = MONO[v]
        body = (f'<rect x="0" y="0" width="20" height="100" rx="2.5" fill="{stem_c}"/>'
                f'<path fill="{bowl_c}" d="M27 0H44A28 28 0 0 1 44 56H27V40H44A12 12 0 0 0 44 16H27Z"/>')
        return Art(body, (0, 0, 72, 100), defs=defs)

    def name_art(self, v, cap):
        c = {"colour": "#102542", "reverse": "#FFFFFF"}.get(v, MONO.get(v))
        return text_art("Prajura", "Fraunces", cap, c, tracking=-0.005,
                        axes={"wght": 600, "opsz": 72, "SOFT": 0, "WONK": 0})

    def sub_art(self, v, cap, tagline=False):
        c = {"colour": "#8F6E2C", "reverse": "#C7A04A"}.get(v, MONO.get(v))
        return text_art("CONSULTANCY SERVICES", "Inter", cap, c, tracking=0.2, axes={"wght": 600, "opsz": 14})

    fit_sub = True  # stretch the sub-line to exactly the width of "Prajura"


class Achuthams:
    slug, name = "achuthams", "Achutham’s"
    variants = ["colour", "reverse", "black", "white"]
    tagline = "PREMIUM WEDDINGS"
    hero = {"bg": "#0A0A1F", "variant": "reverse"}
    tile = {"bg": "#0A0A1F", "variant": "reverse"}
    light_bg, dark_bg = "#FFFFFF", "#0A0A1F"
    palette = [("Midnight", "#0A0A1F", "Primary background"),
               ("Nebula", "#1A1A3E", "Wordmark on light, panels"),
               ("Gold", "#D4AF37", "Mark, wordmark on dark"),
               ("Dark gold", "#B8860B", "Gold gradient end, tagline on light"),
               ("Pale gold", "#F5E6B8", "Gold gradient highlight"),
               ("Burgundy", "#8B2635", "Accent")]
    fonts = [("Cormorant Garamond SemiBold (600)", "Wordmark, monogram", "https://fonts.google.com/specimen/Cormorant+Garamond"),
             ("Montserrat SemiBold (600), letter-spaced caps", "Tagline, body", "https://fonts.google.com/specimen/Montserrat"),
             ("Playfair Display", "Website headings", "https://fonts.google.com/specimen/Playfair+Display")]
    story = ("No logo file existed — the website used a generic crown icon next to the name. "
             "New mark: an “A” monogram in Cormorant Garamond inside a double gold ring "
             "(the wedding band), crowned by a cut diamond where the rings open (the jewellery). "
             "Midnight + gold palette and fonts are taken from achuthams.com.")

    def mark(self, v):
        cx, cy, R, r = 50, 54, 44, 39
        defs = ""
        if v == "colour":
            defs = lin("ac-g-c", [(0, "#E6C158"), (0.5, "#C99A2E"), (1, "#9A7420")], 0.2, 0, 0.8, 1)
            c = "url(#ac-g-c)"
        elif v == "reverse":
            defs = lin("ac-g-r", [(0, "#F5E6B8"), (0.45, "#D4AF37"), (1, "#B8860B")], 0.2, 0, 0.8, 1)
            c = "url(#ac-g-r)"
        else:
            c = MONO[v]

        def arc(rad, gap_deg, sw):
            a0, a1 = math.radians(-90 + gap_deg), math.radians(-90 - gap_deg + 360)
            p0 = (cx + rad * math.cos(a0), cy + rad * math.sin(a0))
            p1 = (cx + rad * math.cos(a1), cy + rad * math.sin(a1))
            return (f'<path fill="none" stroke="{c}" stroke-width="{sw}" stroke-linecap="round" '
                    f'd="M{p0[0]:.3f} {p0[1]:.3f}A{rad} {rad} 0 1 1 {p1[0]:.3f} {p1[1]:.3f}"/>')

        diamond = (f'<path fill="{c}" d="M44.2 1.6H55.8L61 7.1H39Z"/>'
                   f'<path fill="{c}" d="M39 8.6H61L50 21Z"/>')
        A = text_art("A", "CormorantGaramond", 38, c, axes={"wght": 700})
        A = A.at(cx - A.w / 2, cy - 38 / 2 + 1.5)
        body = arc(R, 17, 2.6) + arc(r, 10, 0.9) + diamond + A.body
        return Art(body, (0, 0, 100, 100), (cx - R - 1.3, 1.6, cx + R + 1.3, cy + R + 1.3), defs=defs)

    def name_art(self, v, cap):
        if v == "reverse":
            g = lin("ac-w-r", [(0, "#F5E6B8"), (0.5, "#D4AF37"), (1, "#B8860B")], 0, 0, 0, 1)
            a = text_art("ACHUTHAM’S", "CormorantGaramond", cap, "url(#ac-w-r)", tracking=0.12, axes={"wght": 600})
            a.defs = g
            return a
        c = {"colour": "#1A1A3E"}.get(v, MONO.get(v))
        return text_art("ACHUTHAM’S", "CormorantGaramond", cap, c, tracking=0.12, axes={"wght": 600})

    def sub_art(self, v, cap, tagline=False):
        if not tagline:
            return None
        c = {"colour": "#B8860B", "reverse": "#D4AF37"}.get(v, MONO.get(v))
        return text_art(self.tagline, "Montserrat", cap * 1.08, c, tracking=0.5, axes={"wght": 600})


class APGlobalVentures:
    slug, name = "apglobalventures", "AP Global Ventures"
    variants = ["colour", "reverse", "black", "white"]
    tagline = None
    hero = {"bg": "#0A0A0B", "variant": "reverse"}
    tile = {"bg": "#0A0A0B", "variant": "reverse"}
    light_bg, dark_bg = "#F4F1EA", "#0A0A0B"
    palette = [("Ink", "#0A0A0B", "Wordmark on light, dark backgrounds"),
               ("Cream", "#F4F1EA", "Wordmark on dark, light backgrounds"),
               ("Amber", "#FFB000", "Mark (globe), highlights"),
               ("Deep amber", "#E09A00", "Globe lines, hover")]
    fonts = [("Anton", "Wordmark, monogram, display headings", "https://fonts.google.com/specimen/Anton"),
             ("Inter", "Body, UI", "https://fonts.google.com/specimen/Inter")]
    story = ("No logo file existed — the website only set “AP GLOBAL VENTURES” in Anton. "
             "New mark: a bold “AP” monogram (Anton) on an amber globe with meridian lines — "
             "global reach, one strong signature. Ink / cream / amber palette and Anton type "
             "come straight from apglobalventures.in.")

    def mark(self, v):
        A = text_art("AP", "Anton", 40, "#0A0A0B", tracking=0.03)
        A = A.at(50 - A.w / 2, 50 - 20)
        if v in MONO:
            circle = "M50 0A50 50 0 1 1 49.999 0Z"
            d = A.body.split('d="', 1)[1].split('"', 1)[0]
            tr = A.body.split('transform="', 1)[1].split('"', 1)[0]
            # knock the letters out of the disc
            body = (f'<mask id="apg-m-{v}"><rect width="100" height="100" fill="#fff"/>'
                    f'<g transform="{tr}"><path fill="#000" d="{d}"/></g></mask>'
                    f'<path fill="{MONO[v]}" mask="url(#apg-m-{v})" d="{circle}"/>')
            return Art(body, (0, 0, 100, 100))
        lines = ('<g fill="none" stroke="#E59F00" stroke-width="1.4">'
                 '<ellipse cx="50" cy="50" rx="23" ry="49.2"/><path d="M50 .8V99.2"/>'
                 '<path d="M7 25H93M7 75H93"/></g>')
        body = '<circle cx="50" cy="50" r="50" fill="#FFB000"/>' + lines + A.body
        return Art(body, (0, 0, 100, 100))

    def name_art(self, v, cap):
        c = {"colour": "#0A0A0B", "reverse": "#F4F1EA"}.get(v, MONO.get(v))
        return text_art("AP GLOBAL VENTURES", "Anton", cap, c, tracking=0.09)

    def sub_art(self, v, cap, tagline=False):
        return None


BRANDS = [ApexPetroPro, Prajura, Achuthams, APGlobalVentures]

# --------------------------------------------------------------------------
# lockups (mark height = 200 units)
# --------------------------------------------------------------------------
MH = 200.0


def wordmark(b, v, tagline=False, align="left", name_cap=None):
    name_cap = name_cap or MH * 0.36
    name = b.name_art(v, name_cap).at(0, 0)
    sub_cap = name_cap * (0.30 if not tagline else 0.26)
    sub = b.sub_art(v, sub_cap, tagline)
    if not sub:
        return name
    if getattr(b, "fit_sub", False):
        sub = sub.at(0, 0, name.w / sub.w)
        sub_cap = sub.h
    gap = name_cap * (0.56 if getattr(b, "fit_sub", False) else 0.36)
    y = name.box[3] + gap
    x = name.box[0] if align == "left" else name.box[0] + (name.w - sub.w) / 2
    if sub.w > name.w and align == "left":
        x = name.box[0]
    sub = sub.at(x, y, 1.0)
    g = group(name, sub)
    if align == "center":
        # recentre both lines on the wider one
        W = max(name.w, sub.w)
        name = name.at((W - name.w) / 2, 0)
        sub = sub.at((W - sub.w) / 2, y)
        g = group(name, sub)
    return g


def horizontal(b, v, tagline=False):
    m = b.mark(v).height_to(MH)
    wm = wordmark(b, v, tagline)
    x = m.box[2] + MH * 0.26
    wm = wm.at(x, (MH - wm.h) / 2 + MH * 0.01)
    return group(m, wm)


def stacked(b, v, tagline=False):
    wm = wordmark(b, v, tagline, align="center", name_cap=MH * 0.30)
    m = b.mark(v).height_to(MH)
    W = max(m.w, wm.w)
    m = m.at((W - m.w) / 2, 0)
    wm = wm.at((W - wm.w) / 2, MH + MH * 0.24)
    return group(m, wm)


# --------------------------------------------------------------------------
# rendering helpers
# --------------------------------------------------------------------------
def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").write(text)


def render(svg, png, width=None, height=None):
    os.makedirs(os.path.dirname(png), exist_ok=True)
    args = ["rsvg-convert"] + (["-w", str(width)] if width else []) + (["-h", str(height)] if height else []) + [svg, "-o", png]
    subprocess.run(args, check=True)


def pdf(svg, out):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    subprocess.run(["rsvg-convert", "-f", "pdf", svg, "-o", out], check=True)


def jpg_on(png, bg, out):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    subprocess.run(["convert", png, "-background", bg, "-flatten", "-quality", "93", out], check=True)


def canvas(art, W, H, bg, frac_w=None, frac_h=None, rounded=0):
    """Centre art on a W x H background; scale to frac of width or height."""
    s = min((W * frac_w / art.w) if frac_w else 1e9, (H * frac_h / art.h) if frac_h else 1e9)
    ix0, iy0, ix1, iy1 = art.ink
    cxi, cyi = (ix0 + ix1) / 2, (iy0 + iy1) / 2
    placed = art.at(W / 2 - (cxi - art.box[0]) * s, H / 2 - (cyi - art.box[1]) * s, s)
    rect = f'<rect width="{W}" height="{H}" rx="{rounded}" fill="{bg}"/>'
    return svg_doc(Art(rect + placed.body, (0, 0, W, H), defs=placed.defs), size=(W, H))


# --------------------------------------------------------------------------
# brand sheet (preview.png)
# --------------------------------------------------------------------------
def brand_sheet(b):
    W, H = 2400, 1640
    P = 80
    parts, defs = [], []

    def add(a):
        parts.append(a.body)
        if a.defs:
            defs.append(a.defs)

    def panel(x, y, w, h, bg, art, frac=0.72, stroke=None):
        st = f' stroke="{stroke}" stroke-width="2"' if stroke else ""
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="28" fill="{bg}"{st}/>')
        s = min(w * frac / art.w, h * 0.62 / art.h)
        ix0, iy0, ix1, iy1 = art.ink
        add(art.at(x + w / 2 - ((ix0 + ix1) / 2 - art.box[0]) * s, y + h / 2 - ((iy0 + iy1) / 2 - art.box[1]) * s, s))

    def label(t, x, y, cap=22, c="#5B6472", wgt=600, tr=0.12):
        add(text_art(t, "Inter", cap, c, tracking=tr, axes={"wght": wgt, "opsz": 14}).at(x, y))

    parts.append(f'<rect width="{W}" height="{H}" fill="#F5F6F8"/>')
    add(text_art(b.name, "Inter", 46, "#111318", axes={"wght": 700, "opsz": 32}).at(P, P))
    label("BRAND MEDIA KIT", W - P - 330, P + 12, 24, "#8A93A3")
    tg = b.tagline is not None
    top = P + 100
    pw = (W - 2 * P - 40) / 2
    panel(P, top, pw, 520, b.light_bg, horizontal(b, "colour", tg), stroke="#E3E6EB")
    panel(P + pw + 40, top, pw, 520, b.dark_bg, horizontal(b, "reverse", tg))
    label("PRIMARY · ON LIGHT", P, top + 548)
    label("PRIMARY · ON DARK", P + pw + 40, top + 548)
    y2 = top + 620
    sw = (W - 2 * P - 3 * 40) / 4
    cells = [(b.light_bg, stacked(b, "colour"), "STACKED", "#E3E6EB"),
             ("#FFFFFF", b.mark("colour" if b.slug != "apglobalventures" else "colour"), "MARK", "#E3E6EB"),
             ("#FFFFFF", b.mark("black"), "ONE-COLOUR BLACK", "#E3E6EB"),
             (b.dark_bg if b.slug != "apglobalventures" else "#FFB000", b.mark("white"), "ONE-COLOUR WHITE", None)]
    for i, (bg, art, lab, stroke) in enumerate(cells):
        x = P + i * (sw + 40)
        panel(x, y2, sw, 380, bg, art, frac=0.6 if lab != "STACKED" else 0.7, stroke=stroke)
        label(lab, x, y2 + 408)
    y3 = y2 + 480
    pal = b.palette
    cw = (W - 2 * P - (len(pal) - 1) * 24) / len(pal)
    for i, (n, hx, _) in enumerate(pal):
        x = P + i * (cw + 24)
        parts.append(f'<rect x="{x:.1f}" y="{y3}" width="{cw:.1f}" height="120" rx="18" fill="{hx}" stroke="#DADDE3" stroke-width="2"/>')
        label(n.upper(), x, y3 + 150, 20, "#2A2F38", 700, 0.08)
        label(hx, x, y3 + 186, 20, "#6B7380", 500, 0.04)
    fonts = "  ·  ".join(f[0] for f in b.fonts)
    label("TYPE  " + fonts.upper(), P, H - P + 6, 19, "#6B7380", 600, 0.06)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'viewBox="0 0 {W} {H}" width="{W}" height="{H}"><defs>{"".join(dict.fromkeys(defs))}</defs>'
            f'{"".join(parts)}</svg>')


# --------------------------------------------------------------------------
# README per brand
# --------------------------------------------------------------------------
def rgb(hx):
    h = hx.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def cmyk(hx):
    r, g, b_ = (c / 255 for c in rgb(hx))
    k = 1 - max(r, g, b_)
    if k >= 1:
        return (0, 0, 0, 100)
    return tuple(round(100 * v) for v in ((1 - r - k) / (1 - k), (1 - g - k) / (1 - k), (1 - b_ - k) / (1 - k), k))


def readme(b, files):
    L = [f"# {b.name} — brand media kit", "", f"![{b.name} brand sheet](preview.png)", "", b.story, "",
         "## Which file do I use?", "",
         "| I need… | Use |", "|---|---|",
         "| Website header, documents, presentations (light background) | `logo/png/logo-horizontal-colour.png` or `logo/svg/logo-horizontal-colour.svg` |",
         "| Same, on a dark background | `logo/png/logo-horizontal-reverse.png` |",
         "| Square-ish spaces (posters, flyers, shop boards) | `logo/png/logo-stacked-colour.png` |",
         "| Printer / sign maker / designer | `logo/pdf/` (vector) or `logo/svg/` |",
         "| WhatsApp, Instagram, Facebook, Google Business profile photo | `social/profile-1080.png` |",
         "| Link preview / website share image | `social/og-1200x630.png` |",
         "| LinkedIn / Facebook / X cover | `social/cover-1584x396.png` |",
         "| Website favicon, app icon | `icons/` |",
         "| Email, WhatsApp, PowerPoint (no transparency issues) | `logo/jpg/` (on white or on brand dark) |", ""]
    if b.slug == "apexpetropro":
        L += ["Print / embroidery / vinyl: use the **flat** files (`*-flat.*`) — two solid gradients, no blended raster shading.", ""]
    L += ["## Colours", "", "| Colour | HEX | RGB | CMYK (approx.) | Used for |", "|---|---|---|---|---|"]
    for n, hx, use in b.palette:
        L.append(f"| ![{hx}](https://placehold.co/18x18/{hx[1:]}/{hx[1:]}.png) {n} | `{hx}` | {', '.join(map(str, rgb(hx)))} | {'/'.join(map(str, cmyk(hx)))} | {use} |")
    if getattr(b, "extra_palette", None):
        L += ["", "Vertical accents (used sparingly on top of navy + gold):", ""]
        L += [f"- **{n}** `{hx}`" for n, hx in b.extra_palette]
    L += ["", "## Typography", ""]
    L += [f"- **{n}** — {use} ([Google Fonts]({url}), free / OFL)" for n, use, url in b.fonts]
    L += ["", "The logo files do **not** need these fonts installed — all text is converted to outlines.", "",
          "## Logo variants", "",
          "- **colour** — full-colour, for white / light backgrounds",
          "- **reverse** — for dark or brand-colour backgrounds",
          "- **black** / **white** — one-colour, for stamps, single-colour print, watermarks, engraving"]
    if b.slug == "apexpetropro":
        L.append("- **flat** — full-colour pure vector (no blended shading) for print, embroidery, vinyl")
    L += ["", "Lockups: `mark` (symbol only), `wordmark` (name only), `logo-horizontal`, `logo-stacked`"
          + (", `logo-horizontal-tagline` / `logo-stacked-tagline`" if b.tagline else "") + ".", "",
          "## Usage", "",
          "- Keep clear space around the logo of at least the height of the mark’s top quarter.",
          "- Minimum size: horizontal logo 120 px / 30 mm wide; mark alone 24 px / 8 mm.",
          "- Don’t stretch, recolour, rotate, add shadows/outlines or place the colour logo on busy photos — use the reverse or white version instead.",
          "", "## Files", ""]
    L += [f"- `{f}`" for f in sorted(files)]
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------
def build(b):
    out = os.path.join(KIT, b.slug)
    if os.path.isdir(out):
        shutil.rmtree(out)
    files = []
    sv = lambda n: os.path.join(out, "logo", "svg", n + ".svg")
    lockups = {"mark": lambda v: b.mark(v), "wordmark": lambda v: wordmark(b, v),
               "logo-horizontal": lambda v: horizontal(b, v), "logo-stacked": lambda v: stacked(b, v)}
    if b.tagline:
        lockups["logo-horizontal-tagline"] = lambda v: horizontal(b, v, True)
        lockups["logo-stacked-tagline"] = lambda v: stacked(b, v, True)
        lockups["wordmark-tagline"] = lambda v: wordmark(b, v, True)
    for kind, fn in lockups.items():
        for v in b.variants:
            n = f"{kind}-{v}"
            art = fn(v)
            write(sv(n), svg_doc(art))
            png = os.path.join(out, "logo", "png", n + ".png")
            if kind == "mark":
                aspect = art.w / art.h
                render(sv(n), png, *((2048, None) if aspect >= 1 else (None, 2048)))
            elif kind.startswith("logo-stacked"):
                render(sv(n), png, None, 2400)
            else:
                render(sv(n), png, 4000)
            pdf(sv(n), os.path.join(out, "logo", "pdf", n + ".pdf"))
            if v in ("colour", "flat") and kind in ("logo-horizontal", "logo-stacked", "mark", "logo-horizontal-tagline"):
                jpg_on(png, "white", os.path.join(out, "logo", "jpg", f"{n}_on-white.jpg"))
            if v == "reverse" and kind in ("logo-horizontal", "logo-stacked", "mark", "logo-horizontal-tagline"):
                jpg_on(png, b.dark_bg, os.path.join(out, "logo", "jpg", f"{n}_on-dark.jpg"))
    # icons
    ic = os.path.join(out, "icons")
    tile_mark = b.mark(b.tile["variant"])
    write(os.path.join(ic, "favicon.svg"), canvas(tile_mark, 512, 512, b.tile["bg"], 0.66, 0.66, rounded=112))
    write(os.path.join(SRC, "_tmp", "app.svg"), canvas(tile_mark, 1024, 1024, b.tile["bg"], 0.62, 0.62))
    render(os.path.join(SRC, "_tmp", "app.svg"), os.path.join(ic, "app-icon-1024.png"), 1024)
    for s, n in [(512, "icon-512.png"), (192, "icon-192.png"), (180, "apple-touch-icon-180.png"),
                 (48, "favicon-48.png"), (32, "favicon-32.png"), (16, "favicon-16.png")]:
        src = os.path.join(SRC, "_tmp", "app.svg") if n.startswith("apple") else os.path.join(ic, "favicon.svg")
        render(src, os.path.join(ic, n), s)
    subprocess.run(["convert", os.path.join(ic, "favicon-16.png"), os.path.join(ic, "favicon-32.png"),
                    os.path.join(ic, "favicon-48.png"), os.path.join(ic, "favicon.ico")], check=True)
    # social
    so = os.path.join(out, "social")
    hv, hb_ = b.hero["variant"], b.hero["bg"]
    for name, (Wd, Ht), art, fw, fh in [
        ("profile-1080", (1080, 1080), b.mark(b.tile["variant"]), 0.56, 0.56),
        ("og-1200x630", (1200, 630), horizontal(b, hv, bool(b.tagline)), 0.72, 0.42),
        ("cover-1584x396", (1584, 396), horizontal(b, hv, bool(b.tagline)), 0.5, 0.42),
    ]:
        bg = b.tile["bg"] if name.startswith("profile") else hb_
        tmp = os.path.join(SRC, "_tmp", name + ".svg")
        write(tmp, canvas(art, Wd, Ht, bg, fw, fh))
        render(tmp, os.path.join(so, name + ".png"), Wd)
    # preview sheet
    tmp = os.path.join(SRC, "_tmp", "sheet.svg")
    write(tmp, brand_sheet(b))
    render(tmp, os.path.join(out, "preview.png"), 2400)
    for root, _, fs in os.walk(out):
        files += [os.path.relpath(os.path.join(root, f), out) for f in fs]
    write(os.path.join(out, "README.md"), readme(b, files))
    print(b.slug, len(files), "files")


if __name__ == "__main__":
    only = sys.argv[1:]
    for B in BRANDS:
        if not only or B.slug in only:
            build(B())
    shutil.rmtree(os.path.join(SRC, "_tmp"), ignore_errors=True)
