#!/usr/bin/env python3
"""Hot-pixel threshold study from a hit catalog (instant; no JPEG reprocessing).

A position is "hot" if it appears in >= K distinct frames. The right K scales
with frame count: over hundreds of frames, K=2 wrongly kills real one-off hits
that happen to share a neighbourhood with any other hit. This shows how the
candidate / streak counts move with K, and whether a given hit survives.

Usage: python3 recur.py BATCH_DIR [hero_x hero_y]
"""
import sys, os, json
from collections import defaultdict
from detect import is_streak

GRID = 5  # px bucket for "same position"

def load(batch_dir):
    cat = json.load(open(os.path.join(batch_dir, "hits.json")))
    frames = sorted(cat)
    hits = []  # (hit, frame_index)
    for fi, b in enumerate(frames):
        for h in cat[b]["hits"]:
            hits.append((h, fi))
    return frames, hits

def bucket(h):
    return (round(h["cx"] / GRID), round(h["cy"] / GRID))

def main():
    d = sys.argv[1]
    frames, hits = load(d)
    nf = len(frames)
    bframes = defaultdict(set)
    for h, fi in hits:
        bframes[bucket(h)].add(fi)
    # recurrence distribution
    from collections import Counter
    dist = Counter(len(v) for v in bframes.values())
    print(f"{nf} frames, {len(hits)} raw hits, {len(bframes)} distinct positions")
    print("positions seen in exactly N frames:")
    for n in sorted(dist):
        if n <= 6 or n % 10 == 0:
            print(f"   N={n:<4} {dist[n]} positions")
    print()
    print(f"{'K (hot if seen>=K)':>20} {'hot pos':>8} {'candidates':>11} {'streaks':>8}")
    for K in (2, 3, 4, 5, 8, 12):
        hot = {b for b, fr in bframes.items() if len(fr) >= K}
        cands = [h for h, fi in hits if bucket(h) not in hot]
        streaks = [h for h in cands if is_streak(h)]
        # dedupe streaks by position (one per bucket)
        sb = {bucket(h) for h in streaks}
        print(f"{K:>20} {len(hot):>8} {len(cands):>11} {len(sb):>8}")

    if len(sys.argv) >= 4:
        hx, hy = float(sys.argv[2]), float(sys.argv[3])
        hb = (round(hx / GRID), round(hy / GRID))
        seen = len(bframes.get(hb, set()))
        print(f"\nhero ({hx:.0f},{hy:.0f}) bucket seen in {seen} frame(s) "
              f"-> {'survives' if seen < 2 else 'flagged hot'} at K=2; "
              f"survives up to K={seen}")

if __name__ == "__main__":
    main()
