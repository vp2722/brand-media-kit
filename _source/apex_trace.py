"""Vectorise the existing ApexPetroPro flame-A (559x600 raster) into:
  sil.d     - full silhouette (every opaque pixel), crisp vector outline
  orange.d  - the orange/flame region, for the flat 2-colour and reverse versions
  fill.jpg  - the original colouring, edge-extended and upscaled; it is clipped
              by sil.d so edges stay vector-sharp while the blended gradients
              of the original survive.
Usage: python apex_trace.py <logo.png> <outdir>"""
import io, json, os, re, subprocess, sys, tempfile

import numpy as np
from PIL import Image, ImageFilter

src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
im = Image.open(src).convert("RGBA")
W0, H0 = im.size
K = 6                          # trace at 6x for smooth curves
W, H = W0 * K, H0 * K
o = np.array(im).astype(float)
alpha = o[..., 3] / 255.0
# orange-vs-blue decided on a smoothed red-blue difference, so blended zones
# split along a clean line instead of a noisy one
diff = Image.fromarray(np.clip((o[..., 0] - o[..., 2]) * 0.5 + 128, 0, 255).astype("uint8"))
diff = np.array(diff.filter(ImageFilter.GaussianBlur(2.5))).astype(float) - 128
masks = {"sil": alpha, "orange": alpha * (diff >= 0)}

paths = {}
with tempfile.TemporaryDirectory() as td:
    for name, soft in masks.items():
        f = Image.fromarray((soft * 255).astype("uint8")).resize((W, H), Image.BICUBIC)
        f = f.filter(ImageFilter.GaussianBlur(K * 0.9))
        bm = f.point(lambda v: 0 if v > 127 else 255).convert("1")
        pbm, svg = f"{td}/{name}.pbm", f"{td}/{name}.svg"
        bm.save(pbm)
        subprocess.run(["potrace", "-s", "-t", "60", "-a", "1.25", "-O", "0.8", "--flat",
                        "-o", svg, pbm], check=True)
        d = " ".join(re.findall(r'<path d="([^"]+)"', open(svg).read()))
        paths[name] = re.sub(r"\s+", " ", d)

# potrace coords: translate(0,H) scale(0.1,-0.1) in 6x space -> map to original px
paths["transform"] = f"scale({1/K}) translate(0,{H}) scale(0.1,-0.1)"
paths["size"] = [W0, H0]

# colour fill: normalised convolution pushes edge colours outward so the
# clip edge never shows a dark/transparent fringe
rgb = o[..., :3]
a = alpha[..., None]


def box(x, r):
    """Separable box blur (mean over a (2r+1)^2 window), edges clamped."""
    for ax in (0, 1):
        pad = [(0, 0)] * x.ndim
        pad[ax] = (r + 1, r)
        c = np.cumsum(np.pad(x, pad, mode="edge"), axis=ax)
        hi = np.take(c, range(2 * r + 1, c.shape[ax]), axis=ax)
        lo = np.take(c, range(0, c.shape[ax] - 2 * r - 1), axis=ax)
        x = (hi - lo) / (2 * r + 1)
    return x


solid = (a > 0.97).astype(float)   # semi-transparent edge pixels carry a halo: ignore them
solid = (box(solid, 2) > 0.999).astype(float)  # ...and the 2-px rim of dark AI fringe inside the edge
num = sum(box(rgb * solid, r) for r in (2, 4, 8, 16, 32, 64))
den = sum(box(solid, r) for r in (2, 4, 8, 16, 32, 64))
est = num / np.maximum(den, 1e-6)
filled = np.where(solid > 0, rgb, est)
img = Image.fromarray(np.clip(filled, 0, 255).astype("uint8"), "RGB").resize((W0 * 4, H0 * 4), Image.LANCZOS)
img = img.filter(ImageFilter.GaussianBlur(1.2))  # soften JPEG-ish AI noise; edges come from the clip
img.save(f"{out}/fill.jpg", quality=90, optimize=True)
json.dump(paths, open(f"{out}/paths.json", "w"))
print("ok", {k: len(v) for k, v in paths.items() if isinstance(v, str)})
