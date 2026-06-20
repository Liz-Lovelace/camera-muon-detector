#!/usr/bin/env python3
"""Plot per-frame event/noise counts over capture order -> heat trend.

No matplotlib (broken under numpy2 here) -- draws the chart with PIL. Two
series over the frame sequence:
  raw clusters / frame   (particle-ish hits, incl. warm pixels)
  lit pixels >25 / frame (noise floor; the clearest thermal indicator)
A rising trend = sensor heating during the run.

Usage: python3 graph.py BATCH_DIR
"""
import sys, os, glob
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from detect import luminance, find_hits

def series(batch_dir):
    fs = sorted(glob.glob(os.path.join(batch_dir, "*.jpg")))
    fs = [f for f in fs if "stack_" not in os.path.basename(f)]
    clusters, litpix = [], []
    for f in fs:
        lum = luminance(f)
        clusters.append(len(find_hits(lum)))
        litpix.append(int((lum > 25).sum()))
    return fs, clusters, litpix

def plot(xs, series_list, batch_dir):
    W, H = 1100, 640
    L, R, T, B = 70, 20, 50, 50
    pw, ph = W - L - R, H - T - B
    img = Image.new("RGB", (W, H), (18, 18, 22))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
        fbig = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
    except Exception:
        font = fbig = ImageFont.load_default()
    n = max(1, len(xs) - 1)
    d.text((L, 12), f"{os.path.basename(batch_dir.rstrip('/'))}: events over capture order "
                    f"({len(xs)} frames)", fill=(230, 230, 230), font=fbig)
    # axes
    d.rectangle([L, T, L + pw, T + ph], outline=(90, 90, 90))
    for (label, data, color) in series_list:
        mx = max(1, max(data))
        pts = [(L + pw * i / n, T + ph - ph * v / mx) for i, v in enumerate(data)]
        d.line(pts, fill=color, width=2)
        # trend line
        a, b = np.polyfit(np.arange(len(data)), np.array(data, float), 1)
        y0 = T + ph - ph * b / mx
        y1 = T + ph - ph * (a * (len(data) - 1) + b) / mx
        d.line([(L, y0), (L + pw, y1)], fill=color, width=1)
    # legend
    yy = T + 6
    for (label, data, color) in series_list:
        a, _ = np.polyfit(np.arange(len(data)), np.array(data, float), 1)
        d.rectangle([L + pw - 360, yy, L + pw - 346, yy + 12], fill=color)
        d.text((L + pw - 340, yy - 2),
               f"{label}  (max {max(data)}, slope {a:+.2f}/frame)", fill=color, font=font)
        yy += 20
    d.text((L, T + ph + 12), "frame # (time ->)", fill=(180, 180, 180), font=font)
    out = os.path.join(batch_dir, "events_over_time.png")
    img.save(out)
    return out

def main():
    d = sys.argv[1] if len(sys.argv) > 1 else "captures"
    fs, clusters, litpix = series(d)
    if not fs:
        print("no frames"); return
    xs = list(range(1, len(fs) + 1))
    out = plot(xs, [("raw clusters/frame", clusters, (120, 200, 255)),
                    ("lit pixels>25/frame", litpix, (255, 170, 90))], d)
    print(f"{len(fs)} frames. clusters first/last5 = "
          f"{np.mean(clusters[:5]):.1f}/{np.mean(clusters[-5:]):.1f}; "
          f"litpix = {np.mean(litpix[:5]):.0f}/{np.mean(litpix[-5:]):.0f}")
    print(os.path.abspath(out))

if __name__ == "__main__":
    main()
