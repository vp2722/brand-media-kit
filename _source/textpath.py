"""Turn a line of text into SVG path data (outlined glyphs) so logos never
depend on installed fonts. Uses HarfBuzz for shaping/kerning and fontTools
for outlines; variable-font axes (wght, opsz, ...) are pinned per call."""
import os
from functools import lru_cache

import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.varLib.instancer import instantiateVariableFont

FONT_DIR = os.path.join(os.path.dirname(__file__), "fonts")


@lru_cache(maxsize=None)
def _load(font, axes):
    path = os.path.join(FONT_DIR, font + ".ttf")
    blob = hb.Blob.from_file_path(path)
    face = hb.Face(blob)
    hbfont = hb.Font(face)
    tt = TTFont(path)
    if axes:
        hbfont.set_variations(dict(axes))
        if "fvar" in tt:
            tt = instantiateVariableFont(tt, dict(axes))
    return hbfont, tt


def text_path(text, font, size, x=0.0, y=0.0, tracking=0.0, axes=None, features=None):
    """Return dict(d, width, bbox) for `text` with its baseline at y.
    tracking is extra space per letter in em units (0.1 = 10% of size)."""
    axes_key = tuple(sorted((axes or {}).items()))
    hbfont, tt = _load(font, axes_key)
    upem = tt["head"].unitsPerEm
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hbfont, buf, features or {"kern": True, "liga": True})
    gs = tt.getGlyphSet()
    order = tt.getGlyphOrder()
    scale = size / upem
    pen_x = 0.0
    parts = []
    bp = BoundsPen(gs)
    n = len(buf.glyph_infos)
    for i, (info, pos) in enumerate(zip(buf.glyph_infos, buf.glyph_positions)):
        name = order[info.codepoint]
        sp = SVGPathPen(gs, ntos=lambda v: ("%.2f" % v).rstrip("0").rstrip("."))
        gx = x + (pen_x + pos.x_offset) * scale
        gy = y - pos.y_offset * scale
        tp = TransformPen(sp, (scale, 0, 0, -scale, gx, gy))
        gs[name].draw(tp)
        gs[name].draw(TransformPen(bp, (scale, 0, 0, -scale, gx, gy)))
        parts.append(sp.getCommands())
        pen_x += pos.x_advance
        if i < n - 1:
            pen_x += tracking * upem
    width = pen_x * scale
    return {"d": " ".join(p for p in parts if p), "width": width, "bbox": bp.bounds}


def cap_height(font, size, axes=None):
    axes_key = tuple(sorted((axes or {}).items()))
    _, tt = _load(font, axes_key)
    os2 = tt["OS/2"]
    ch = getattr(os2, "sCapHeight", 0) or int(tt["head"].unitsPerEm * 0.7)
    return ch * size / tt["head"].unitsPerEm
