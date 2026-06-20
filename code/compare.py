#!/usr/bin/env python3
"""Compare hit statistics across batches (e.g. flat vs 45-degree tilt).

Usage: python3 compare.py DIR1 DIR2 [DIR3 ...]

For each batch reports: frames, total clusters, hot-pixel positions removed,
cosmic-ray candidates, streak-like candidates (elong>=3 & npix>=4), and the
candidate / streak rate per frame. The streak rate is the key number for the
tilt experiment: a 45-deg sensor should graze more near-vertical muons and so
yield more elongated tracks than a flat sensor.
"""
import sys, os, glob
from detect import luminance, find_hits, is_streak as STREAK

MATCH = 3.0

def stats(batch_dir):
    files = sorted(glob.glob(os.path.join(batch_dir, "*.jpg")))
    allhits = []
    for f in files:
        for h in find_hits(luminance(f)):
            allhits.append((h, f))
    cands, hotpos = [], set()
    for h, f in allhits:
        seen = {ff for hh, ff in allhits
                if abs(hh["cx"] - h["cx"]) <= MATCH and abs(hh["cy"] - h["cy"]) <= MATCH}
        if len(seen) >= 2:
            hotpos.add((round(h["cx"]), round(h["cy"])))
        else:
            cands.append(h)
    nf = max(1, len(files))
    streaks = [h for h in cands if STREAK(h)]
    return dict(name=os.path.basename(batch_dir.rstrip("/")), frames=len(files),
                clusters=len(allhits), hot=len(hotpos), cand=len(cands),
                streak=len(streaks),
                cand_rate=len(cands) / nf, streak_rate=len(streaks) / nf,
                top=sorted(cands, key=lambda h: -h["peak"])[:3])

def main():
    dirs = sys.argv[1:]
    if len(dirs) < 1:
        print("usage: compare.py DIR1 [DIR2 ...]"); return
    rows = [stats(d) for d in dirs]
    hdr = f"{'batch':<26}{'frames':>7}{'cand':>6}{'hotpx':>6}{'streak':>7}{'cand/fr':>9}{'streak/fr':>10}"
    print(hdr); print("-" * len(hdr))
    for r in rows:
        print(f"{r['name']:<26}{r['frames']:>7}{r['cand']:>6}{r['hot']:>6}"
              f"{r['streak']:>7}{r['cand_rate']:>9.2f}{r['streak_rate']:>10.3f}")
    for r in rows:
        print(f"\n{r['name']} brightest candidates:")
        for h in r["top"]:
            tag = " STREAK" if STREAK(h) else ""
            print(f"  ({h['cx']:.0f},{h['cy']:.0f}) peak={h['peak']} "
                  f"npix={h['npix']} elong={h['elong']}{tag}")

if __name__ == "__main__":
    main()
