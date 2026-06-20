#!/usr/bin/env python3
"""Blocky, lossless-upscale collage of candidate crops.

Each source pixel becomes a big solid rectangle (nearest-neighbour = no
interpolation, exact values), with thin grid lines so individual pixels read
as distinct blocks. True RGB colour is preserved; brightness is normalised
per tile (so faint tracks are visible) and the real peak value is labelled so
the scaling is honest. Output is PNG (lossless, no JPEG re-encode).

Reads the lossless 20px crops in <batch>/candidates/ (made by rawcrop.py).
Usage: python3 collage.py BATCH_DIR [zoom] [cols]
"""
import sys, os, glob, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont

def label_for(fn):
    b = os.path.basename(fn)
    m = re.search(r"muon_\d+_(\d+)_x(\d+)_y(\d+)", b)
    if m:
        return f"t{m.group(1)} ({m.group(2)},{m.group(3)})"
    return b

def make_tile(png, zoom):
    arr = np.asarray(Image.open(png).convert("RGB")).astype(np.float32)
    lum = arr.max(axis=2)
    peak = int(lum.max())
    scale = 255.0 / max(1.0, peak)            # per-tile normalise, keep RGB ratios
    disp = np.clip(arr * scale, 0, 255).astype("uint8")
    h, w, _ = disp.shape
    big = Image.fromarray(disp).resize((w * zoom, h * zoom), Image.NEAREST)
    return big, peak

def main():
    d = sys.argv[1]
    zoom = int(sys.argv[2]) if len(sys.argv) > 2 else 16
    cols = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    pngs = sorted(p for p in glob.glob(os.path.join(d, "candidates", "*px.png")))
    if not pngs:
        print("no candidate crops in", os.path.join(d, "candidates")); return
    tiles = [make_tile(p, zoom) for p in pngs]
    tw, th = tiles[0][0].size
    LAB = 28
    rows = (len(tiles) + cols - 1) // cols
    PAD = 10
    W = cols * tw + (cols + 1) * PAD
    H = rows * (th + LAB) + (rows + 1) * PAD
    sheet = Image.new("RGB", (W, H), (16, 16, 20))
    dd = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
    except Exception:
        font = ImageFont.load_default()
    for i, ((tile, peak), p) in enumerate(zip(tiles, pngs)):
        r, c = divmod(i, cols)
        ox = PAD + c * (tw + PAD)
        oy = PAD + r * (th + LAB + PAD)
        sheet.paste(tile, (ox, oy))
        dd.text((ox + 2, oy + th + 4), f"{label_for(p)}  peak={peak}",
                fill=(210, 210, 210), font=font)
    out = os.path.join(d, "candidates", "collage.png")
    sheet.save(out)
    print(f"{len(tiles)} candidates, zoom {zoom}x  ->")
    print(os.path.abspath(out))

if __name__ == "__main__":
    main()
