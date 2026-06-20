#!/usr/bin/env python3
"""Cosmic-ray / muon hit finder for dark-frame JPEGs.

A "hit" is a connected cluster of pixels whose luminance exceeds THRESH.
We measure per-cluster:
  peak      brightest pixel value (0-255)
  npix      number of pixels in the cluster
  cx,cy     intensity-weighted centroid
  w,h       bounding-box size
  elong     max(w,h)/min(w,h)  -> high == streak (angled muon track)
A long streak is the classic signature of a muon crossing the sensor at a
shallow angle; a compact blob is a more head-on particle or a hot pixel.
"""
import sys, glob, json, os
import numpy as np
from PIL import Image, ImageFile
ImageFile.LOAD_TRUNCATED_IMAGES = True   # tolerate frames still being written

THRESH = 40      # luminance above background to count as lit
MINPIX = 2       # ignore single-pixel specks (read noise)

def luminance(path):
    a = np.asarray(Image.open(path)).astype(np.int16)
    return a.max(axis=2) if a.ndim == 3 else a

def _cluster(coords):
    """8-connected clustering over a small set of (y,x) lit pixels.
    Returns list of lists of indices into coords. O(n) via a coord->index map."""
    pts = {(int(y), int(x)): i for i, (y, x) in enumerate(coords)}
    seen = [False] * len(coords)
    groups = []
    for start in range(len(coords)):
        if seen[start]:
            continue
        stack = [start]
        seen[start] = True
        grp = []
        while stack:
            idx = stack.pop()
            grp.append(idx)
            y, x = int(coords[idx][0]), int(coords[idx][1])
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    j = pts.get((y + dy, x + dx))
                    if j is not None and not seen[j]:
                        seen[j] = True
                        stack.append(j)
        groups.append(grp)
    return groups

def find_hits(lum, thresh=THRESH, minpix=MINPIX):
    ys, xs = np.where(lum > thresh)
    hits = []
    if len(xs) == 0:
        return hits
    Himg, Wimg = lum.shape
    coords = list(zip(ys.tolist(), xs.tolist()))
    for grp in _cluster(coords):
        if len(grp) < minpix:
            continue
        gy = np.array([coords[i][0] for i in grp])
        gx = np.array([coords[i][1] for i in grp])
        vals = lum[gy, gx].astype(float)
        cx = float((gx * vals).sum() / vals.sum())
        cy = float((gy * vals).sum() / vals.sum())
        w = int(gx.max() - gx.min() + 1)
        h = int(gy.max() - gy.min() + 1)
        elong = max(w, h) / max(1, min(w, h))
        # rotation-invariant elongation from intensity-weighted second moments
        # (PCA): a diagonal track has bbox elong~1 but high 'aniso'. aniso =
        # sqrt(lambda_major/lambda_minor); 'length' ~ 4*sqrt(lambda_major) px.
        aniso, length = 1.0, 0.0
        if len(grp) >= 3:
            dx = gx - cx; dy = gy - cy
            W = vals.sum()
            sxx = (vals * dx * dx).sum() / W
            syy = (vals * dy * dy).sum() / W
            sxy = (vals * dx * dy).sum() / W
            tr = sxx + syy
            det = sxx * syy - sxy * sxy
            disc = max(0.0, (tr * tr) / 4 - det) ** 0.5
            l1 = tr / 2 + disc          # major eigenvalue
            # floor the minor axis at 1/4 px^2 variance so a near-collinear
            # cluster can't blow aniso up to meaningless thousands.
            l2 = max(0.25, tr / 2 - disc)
            aniso = (l1 / l2) ** 0.5
            length = 4 * (l1 ** 0.5)
        edge = int(min(cx, cy, Wimg - 1 - cx, Himg - 1 - cy))  # px to nearest frame edge
        hits.append(dict(peak=int(vals.max()), npix=int(len(grp)),
                         cx=round(cx, 1), cy=round(cy, 1),
                         w=w, h=h, elong=round(elong, 2),
                         aniso=round(aniso, 2), length=round(length, 1),
                         edge=edge))
    hits.sort(key=lambda d: -d["peak"])
    return hits

def is_streak(h, aniso_min=2.0, npix_min=4, edge_min=12):
    """Rotation-invariant streak test: an elongated track at any angle.
    Uses PCA anisotropy (major/minor axis ratio), not the bounding box, so
    diagonal muon tracks are caught even though their bbox is near-square.
    Hits hugging the frame edge are excluded (corner amp-glow fakes streaks)."""
    return (h.get("aniso", 1.0) >= aniso_min and h["npix"] >= npix_min
            and h.get("edge", 999) >= edge_min)

def main():
    files = sys.argv[1:] or sorted(glob.glob("captures/*.jpg"))
    catalog = {}
    for f in files:
        hits = find_hits(luminance(f))
        catalog[os.path.basename(f)] = hits
        streaks = [h for h in hits if is_streak(h)]
        print(f"{os.path.basename(f)}: {len(hits)} clusters, "
              f"{len(streaks)} streak-like  "
              f"(brightest peak={hits[0]['peak'] if hits else 0})")
        for h in hits[:5]:
            tag = "  <-- STREAK" if is_streak(h) else ""
            print(f"    ({h['cx']:.0f},{h['cy']:.0f}) peak={h['peak']} "
                  f"npix={h['npix']} aniso={h.get('aniso')} len~{h.get('length')}px{tag}")
    json.dump(catalog, open("captures/catalog.json", "w"), indent=1)
    print("\ncatalog -> captures/catalog.json")

if __name__ == "__main__":
    main()
