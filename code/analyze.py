#!/usr/bin/env python3
"""Cross-frame analysis: separate recurring hot pixels from random cosmic-ray hits.

A real cosmic-ray/muon hit appears at a RANDOM sensor location, so it shows up
in only one frame. A hot pixel (or stuck pixel, or light leak) appears at the
SAME location in many frames. We group hits across frames by proximity and
label any position seen in >=2 frames as 'recurring' (hot pixel / artifact),
and positions seen in exactly one frame as 'cosmic-ray candidates'.
"""
import sys, glob, os
import numpy as np
from detect import luminance, find_hits, is_streak

MATCH_RADIUS = 3.0   # px: hits within this distance across frames = same location

def resolve(args):
    """Accept a directory, explicit files, or nothing (default captures/)."""
    if len(args) == 1 and os.path.isdir(args[0]):
        return sorted(glob.glob(os.path.join(args[0], "*.jpg")))
    return sorted(args or glob.glob("captures/*.jpg"))

def main():
    files = resolve(sys.argv[1:])
    nframes = len(files)
    print(f"frames: {nframes}")
    # collect all hits with their source frame
    allhits = []   # (cx, cy, peak, npix, elong, frame_idx)
    per_frame = []
    for fi, f in enumerate(files):
        hits = find_hits(luminance(f))
        per_frame.append(len(hits))
        for h in hits:
            allhits.append((h, fi))   # full hit dict + source frame index

    # group by proximity (greedy, O(n^2) on the sparse hit list)
    groups = []   # each = list of indices into allhits
    used = [False] * len(allhits)
    for i in range(len(allhits)):
        if used[i]:
            continue
        grp = [i]; used[i] = True
        xi, yi = allhits[i][0]["cx"], allhits[i][0]["cy"]
        for j in range(i + 1, len(allhits)):
            if used[j]:
                continue
            if abs(allhits[j][0]["cx"] - xi) <= MATCH_RADIUS and abs(allhits[j][0]["cy"] - yi) <= MATCH_RADIUS:
                grp.append(j); used[j] = True
        groups.append(grp)

    recurring, candidates = [], []
    for grp in groups:
        frames_seen = {allhits[k][1] for k in grp}
        rep = max((allhits[k][0] for k in grp), key=lambda h: h["peak"])  # brightest member
        rec = dict(rep, nseen=len(frames_seen))
        (recurring if len(frames_seen) >= 2 else candidates).append(rec)

    print(f"hits per frame: {per_frame}  (total {sum(per_frame)})")
    print(f"\nRECURRING positions (>=2 frames) = hot pixels / artifacts: {len(recurring)}")
    for r in sorted(recurring, key=lambda d: -d["nseen"])[:15]:
        print(f"  ({r['cx']:.0f},{r['cy']:.0f}) seen in {r['nseen']}/{nframes} frames  peak={r['peak']}")

    nstreak = sum(1 for c in candidates if is_streak(c))
    print(f"\nCOSMIC-RAY CANDIDATES (1 frame only): {len(candidates)}  "
          f"[{nstreak} streak-like, aniso>=2]")
    for c in sorted(candidates, key=lambda d: (is_streak(d), d["peak"]), reverse=True)[:25]:
        tag = " <-- STREAK" if is_streak(c) else ""
        print(f"  ({c['cx']:.0f},{c['cy']:.0f}) peak={c['peak']} npix={c['npix']} "
              f"aniso={c.get('aniso')} len~{c.get('length')}px{tag}")

    if nframes:
        # crude rate: candidates per frame * (1 frame = 30s live exposure)
        rate = len(candidates) / nframes
        print(f"\n~{rate:.2f} candidate hits / 30s-frame  "
              f"(~{rate*120:.1f} / hour of live exposure)")

if __name__ == "__main__":
    main()
