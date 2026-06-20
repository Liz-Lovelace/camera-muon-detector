#!/usr/bin/env python3
"""Extract a raw NxN pixel square centered on (x,y) from a source frame.

Lossless: decodes the JPEG once and writes the exact pixels to PNG -- no
brightness scaling, no resampling, no JPEG re-encoding (so no stacked
compression artifacts). Also prints the max-RGB luminance grid so the
morphology is visible as text.

Usage: python3 rawcrop.py FILE X Y [SIZE]   (SIZE default 20)
"""
import sys, os
import numpy as np
from PIL import Image, ImageFile
ImageFile.LOAD_TRUNCATED_IMAGES = True

def crop(path, x, y, size=20):
    im = Image.open(path).convert("RGB")
    W, H = im.size
    cx, cy = int(round(x)), int(round(y))
    half = size // 2
    x0 = max(0, min(W - size, cx - half))
    y0 = max(0, min(H - size, cy - half))
    box = (x0, y0, x0 + size, y0 + size)
    sub = im.crop(box)                       # exact pixels, in memory
    outdir = os.path.join(os.path.dirname(os.path.abspath(path)), "candidates")
    os.makedirs(outdir, exist_ok=True)
    base = os.path.splitext(os.path.basename(path))[0]
    fn = os.path.join(outdir, f"{base}_x{cx}_y{cy}_{size}px.png")
    sub.save(fn)                             # PNG = lossless, no re-encode
    return fn, np.asarray(sub), box

if __name__ == "__main__":
    f, x, y = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    size = int(sys.argv[4]) if len(sys.argv) > 4 else 20
    fn, arr, box = crop(f, x, y, size)
    lum = arr.max(axis=2)
    print(f"{os.path.basename(f)}  center=({x:.1f},{y:.1f})  box={box}  -> {fn}")
    print("max-RGB luminance grid (raw values):")
    for row in lum:
        print(" ".join(f"{v:3d}" for v in row))
