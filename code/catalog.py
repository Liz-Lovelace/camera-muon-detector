#!/usr/bin/env python3
"""Build/refresh a hit catalog for a batch so analysis doesn't reprocess JPEGs.

Stores captures/<batch>/hits.json = {filename: [hit, ...]} plus per-frame
noise stats. Incremental: only new frames are processed on re-run. Downstream
analysis loads this instantly and can try different hot-pixel thresholds.

Usage: python3 catalog.py BATCH_DIR
"""
import sys, os, glob, json
from detect import luminance, find_hits

def build(batch_dir):
    path = os.path.join(batch_dir, "hits.json")
    cat = {}
    if os.path.exists(path):
        try:
            cat = json.load(open(path))
        except Exception:
            cat = {}
    fs = sorted(os.path.basename(f) for f in glob.glob(os.path.join(batch_dir, "*.jpg"))
                if "stack_" not in os.path.basename(f))
    new = 0
    for b in fs:
        if b in cat:
            continue
        try:
            lum = luminance(os.path.join(batch_dir, b))
        except Exception:
            continue   # still being written; catch it next run
        hits = find_hits(lum)
        cat[b] = dict(hits=hits, litpix=int((lum > 25).sum()), mean=float(lum.mean()))
        new += 1
        if new % 50 == 0:
            print(f"\r  cataloged {new} new...", end="", flush=True)
    json.dump(cat, open(path, "w"))
    print(f"\ncatalog: {len(cat)} frames total (+{new} new) -> {path}")
    return cat

if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "captures")
