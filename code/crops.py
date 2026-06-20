#!/usr/bin/env python3
"""Export magnified crops of hit candidates for visual inspection.

Usage:
  python3 crops.py [BATCH_DIR]     # auto: top candidates in batch (default captures/)
  python3 crops.py FILE X Y        # one crop centered on (X,Y) of FILE

Writes PNGs to BATCH_DIR/crops/ and prints ABSOLUTE paths (feh-ready).
Each crop: NxN raw pixels, magnified with NEAREST (no smoothing), brightness
autoscaled so dim hits are visible; full-frame coords + peak in the filename.
"""
import sys, os, glob
import numpy as np
from PIL import Image
from detect import luminance, find_hits, is_streak

HALF = 45     # half-size of crop in source px (crop is 2*HALF square)
ZOOM = 7      # magnification
MATCH = 3.0   # px: same position across frames => hot pixel

def export(path, x, y, outdir, peak=None, tag=""):
    os.makedirs(outdir, exist_ok=True)
    im = Image.open(path).convert("RGB")
    W, H = im.size
    x, y = int(round(x)), int(round(y))
    l = max(0, x - HALF); t = max(0, y - HALF)
    r = min(W, x + HALF); b = min(H, y + HALF)
    crop = im.crop((l, t, r, b))
    # autoscale brightness so a dim hit is visible, but keep it honest (note in name)
    arr = np.asarray(crop).astype(np.float32)
    vmax = max(8, arr.max())
    disp = np.clip(arr / vmax * 255, 0, 255).astype("uint8")
    big = Image.fromarray(disp).resize(((r - l) * ZOOM, (b - t) * ZOOM), Image.NEAREST)
    base = os.path.splitext(os.path.basename(path))[0]
    pk = f"_peak{peak}" if peak is not None else ""
    fn = os.path.join(outdir, f"{base}_x{x}_y{y}{pk}{('_'+tag) if tag else ''}.png")
    big.save(fn)
    return fn

def auto(batch_dir, topn=12):
    files = sorted(glob.glob(os.path.join(batch_dir, "*.jpg")))
    outdir = os.path.join(batch_dir, "crops")
    allhits = []   # (h, file)
    for f in files:
        for h in find_hits(luminance(f)):
            allhits.append((h, f))
    # exclude hot pixels: any position seen (within MATCH px) in >=2 distinct frames
    cands = []   # (hit_dict, file)
    for h, f in allhits:
        seen = {ff for hh, ff in allhits
                if abs(hh["cx"] - h["cx"]) <= MATCH and abs(hh["cy"] - h["cy"]) <= MATCH}
        if len(seen) >= 2:
            continue  # hot pixel / artifact
        cands.append((h, f))
    # rank: streaks first, then brightness
    cands.sort(key=lambda t: (is_streak(t[0]), t[0]["peak"]), reverse=True)
    print(f"{len(cands)} cosmic-ray candidates (hot pixels excluded). Exporting top {topn}:\n")
    for h, f in cands[:topn]:
        streak = "STREAK " if is_streak(h) else ""
        fn = export(f, h["cx"], h["cy"], outdir, peak=h["peak"],
                    tag=("streak" if streak else ""))
        print(f"  {streak}peak={h['peak']} npix={h['npix']} aniso={h.get('aniso')} "
              f"len~{h.get('length')}px  ({h['cx']:.0f},{h['cy']:.0f})")
        print(f"    full : {os.path.abspath(f)}")
        print(f"    crop : {fn}")

if __name__ == "__main__":
    if len(sys.argv) >= 4:   # single crop: FILE X Y
        f = sys.argv[1]
        print(export(f, float(sys.argv[2]), float(sys.argv[3]),
                     os.path.join(os.path.dirname(os.path.abspath(f)), "crops")))
    else:                    # batch auto
        batch = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "captures")
        auto(batch)
