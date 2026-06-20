#!/usr/bin/env python3
"""Tile all cosmic-ray candidates into a single labeled contact sheet.

Usage: python3 contact_sheet.py [BATCH_DIR]   (default captures/)

Hot pixels (positions recurring in >=2 frames) are excluded. Each tile is a
magnified crop centered on the hit, labeled with peak / npix / elong /
source-frame coords + time. Streak-like hits are sorted first. The montage is
written to BATCH_DIR/contact_sheet.png and its ABSOLUTE path is printed.
"""
import os, sys, glob
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from detect import luminance, find_hits, is_streak

HERE = os.path.dirname(os.path.abspath(__file__))
CAPS = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "captures")
HALF, ZOOM = 24, 4          # per-tile crop half-size (src px) and magnification
LABELH = 30                 # label strip height under each tile
COLS = 5
PAD = 6
MATCH = 3.0                 # px: same-position across frames => hot pixel

def gather():
    files = sorted(glob.glob(os.path.join(CAPS, "*.jpg")))
    hits = []  # dict + file
    for f in files:
        for h in find_hits(luminance(f)):
            h = dict(h); h["file"] = f
            hits.append(h)
    # mark recurring (hot pixel) by proximity across frames
    keep = []
    for i, h in enumerate(hits):
        seen = {hits[j]["file"] for j in range(len(hits))
                if abs(hits[j]["cx"] - h["cx"]) <= MATCH and abs(hits[j]["cy"] - h["cy"]) <= MATCH}
        if len(seen) < 2:
            keep.append(h)
    keep.sort(key=lambda h: (is_streak(h), h["peak"]), reverse=True)
    return keep

def tile(h):
    im = Image.open(h["file"]).convert("RGB")
    W, Hh = im.size
    x, y = int(round(h["cx"])), int(round(h["cy"]))
    l, t = max(0, x - HALF), max(0, y - HALF)
    r, b = min(W, x + HALF), min(Hh, y + HALF)
    arr = np.asarray(im.crop((l, t, r, b))).astype(np.float32)
    vmax = max(8, arr.max())
    disp = np.clip(arr / vmax * 255, 0, 255).astype("uint8")
    big = Image.fromarray(disp).resize(((r - l) * ZOOM, (b - t) * ZOOM), Image.NEAREST)
    return big

def main():
    cands = gather()
    if not cands:
        print("no candidates"); return
    tiles = [tile(h) for h in cands]
    tw = max(t.width for t in tiles); th = max(t.height for t in tiles)
    cell_h = th + LABELH
    rows = (len(tiles) + COLS - 1) // COLS
    Wm = COLS * tw + (COLS + 1) * PAD
    Hm = rows * cell_h + (rows + 1) * PAD
    sheet = Image.new("RGB", (Wm, Hm), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11)
    except Exception:
        font = ImageFont.load_default()
    for i, (h, t) in enumerate(zip(cands, tiles)):
        rr, cc = divmod(i, COLS)
        ox = PAD + cc * (tw + PAD)
        oy = PAD + rr * (cell_h + PAD)
        sheet.paste(t, (ox, oy))
        streak = "STREAK " if is_streak(h) else ""
        lab1 = f"{streak}pk{h['peak']} n{h['npix']} a{h.get('aniso',1.0)}"
        tstr = os.path.basename(h["file"]).split("_")[2][:6]   # HHMMSS
        lab2 = f"({int(h['cx'])},{int(h['cy'])}) t{tstr}"
        col = (255, 120, 120) if streak else (200, 200, 200)
        d.text((ox + 2, oy + th + 1), lab1, fill=col, font=font)
        d.text((ox + 2, oy + th + 15), lab2, fill=(150, 150, 150), font=font)
    out = os.path.join(CAPS, "contact_sheet.png")
    sheet.save(out)
    print(f"{len(cands)} candidates -> {out}")
    print(out)

if __name__ == "__main__":
    main()
