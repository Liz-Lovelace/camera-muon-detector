#!/usr/bin/env python3
"""'Hyper-exposure': combine all frames in a batch into one image.

Per-pixel MAXIMUM across the stack (max-projection) = the union of every hit
in every frame, as if one very long exposure had caught them all. Done
incrementally so memory stays at one frame, not the whole stack.

Outputs two files in the batch dir:
  stack_max.jpg      honest max-projection (hits are bright on near-black)
  stack_max_boost.jpg  gamma-stretched copy so faint hits/noise are visible

Usage: python3 stack.py BATCH_DIR
"""
import sys, os, glob
import numpy as np
from PIL import Image

def main():
    d = sys.argv[1] if len(sys.argv) > 1 else "captures"
    fs = sorted(glob.glob(os.path.join(d, "*.jpg")))
    fs = [f for f in fs if "stack_" not in os.path.basename(f)]
    if not fs:
        print("no frames"); return
    acc = None
    for i, f in enumerate(fs):
        try:
            a = np.asarray(Image.open(f).convert("RGB"))
        except Exception:
            continue   # frame still being written / unreadable; skip
        acc = a if acc is None else np.maximum(acc, a)
        print(f"\rstacking {i+1}/{len(fs)}", end="", flush=True)
    print()
    out_raw = os.path.join(d, "stack_max.jpg")
    Image.fromarray(acc).save(out_raw, quality=95)
    # gamma stretch so the faint stuff shows (gamma<1 brightens lows)
    g = 0.40
    boost = (np.clip(acc / 255.0, 0, 1) ** g * 255).astype("uint8")
    out_b = os.path.join(d, "stack_max_boost.jpg")
    Image.fromarray(boost).save(out_b, quality=95)
    lit = int((acc.max(axis=2) > 25).sum())
    print(f"{len(fs)} frames stacked. lit(>25) pixels in union: {lit}")
    print(os.path.abspath(out_raw))
    print(os.path.abspath(out_b))

if __name__ == "__main__":
    main()
