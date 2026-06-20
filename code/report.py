#!/usr/bin/env python3
"""Build an HTML morning report for a capture batch (run with the venv python).

Generates, in the batch dir:
  fig_timeline.png   per-frame clusters + noise-floor vs time (heat trend)
  fig_heatmap.png    2D density of all hit locations across the night
  report.html        assembles those + the stack + contact sheet + key stats

Usage: .venv/bin/python report.py BATCH_DIR
"""
import sys, os, glob, datetime
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from detect import luminance, find_hits, is_streak

MATCH = 3.0

def collect(batch_dir):
    fs = sorted(f for f in glob.glob(os.path.join(batch_dir, "*.jpg"))
                if "stack_" not in os.path.basename(f))
    per = []          # per-frame dict
    allhits = []      # (hit, frame_index)
    for i, f in enumerate(fs):
        try:
            lum = luminance(f)
        except Exception:
            continue   # frame still being written / unreadable; skip
        hits = find_hits(lum)
        per.append(dict(f=f, clusters=len(hits),
                        litpix=int((lum > 25).sum()), mean=float(lum.mean()),
                        kb=os.path.getsize(f) / 1024))
        for h in hits:
            allhits.append((h, i))
    # recurrence -> hot vs candidate
    cands, hot = [], []
    for h, i in allhits:
        seen = {j for hh, j in allhits
                if abs(hh["cx"] - h["cx"]) <= MATCH and abs(hh["cy"] - h["cy"]) <= MATCH}
        (hot if len(seen) >= 2 else cands).append(h)
    # collapse hot hit-instances into unique positions (~6px buckets)
    hotpos = {(round(h["cx"] / 6), round(h["cy"] / 6)) for h in hot}
    return fs, per, allhits, cands, hotpos

def fig_timeline(per, out):
    n = np.arange(1, len(per) + 1)
    cl = np.array([p["clusters"] for p in per], float)
    lp = np.array([p["litpix"] for p in per], float)
    fig, ax1 = plt.subplots(figsize=(11, 4.5))
    ax1.plot(n, cl, color="#6cc8ff", lw=1.2, label="raw clusters/frame")
    if len(n) > 1:
        a, b = np.polyfit(n, cl, 1)
        ax1.plot(n, a * n + b, "--", color="#6cc8ff", lw=1, alpha=.7)
    ax1.set_xlabel("frame # (time →)"); ax1.set_ylabel("clusters/frame", color="#6cc8ff")
    ax2 = ax1.twinx()
    ax2.plot(n, lp, color="#ffaa5a", lw=1.2, label="lit pixels>25/frame")
    if len(n) > 1:
        a2, b2 = np.polyfit(n, lp, 1)
        ax2.plot(n, a2 * n + b2, "--", color="#ffaa5a", lw=1, alpha=.7)
    ax2.set_ylabel("noise floor (lit px>25)", color="#ffaa5a")
    ax1.set_title("Events & noise over the night (rising = sensor heating)")
    fig.tight_layout(); fig.savefig(out, dpi=90); plt.close(fig)

def fig_heatmap(allhits, fs, out, W=5184, H=3456, bins=120):
    xs = np.array([h["cx"] for h, _ in allhits])
    ys = np.array([h["cy"] for h, _ in allhits])
    fig, ax = plt.subplots(figsize=(8, 5.4))
    if len(xs):
        ax.hist2d(xs, ys, bins=bins, range=[[0, W], [0, H]], cmap="inferno")
    ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.set_aspect("equal")
    ax.set_title(f"Hit-location density ({len(xs)} hits, {len(fs)} frames)\n"
                 "bright fixed spots = hot pixels; diffuse = cosmic rays")
    fig.tight_layout(); fig.savefig(out, dpi=90); plt.close(fig)

def main():
    d = sys.argv[1] if len(sys.argv) > 1 else "captures"
    fs, per, allhits, cands, hot = collect(d)
    if not fs:
        print("no frames yet"); return
    fig_timeline(per, os.path.join(d, "fig_timeline.png"))
    fig_heatmap(allhits, fs, os.path.join(d, "fig_heatmap.png"))

    streaks = sorted((h for h in cands if is_streak(h)), key=lambda h: -h["aniso"])
    nf = len(fs)
    live_min = nf * 30 / 60.0
    cl = [p["clusters"] for p in per]; lp = [p["litpix"] for p in per]
    def avg(a, s): return np.mean(a[s]) if a else 0
    t = max(1, nf // 3)
    stats = [
        ("frames captured", nf),
        ("live exposure", f"{live_min:.0f} min ({live_min/60:.1f} h)"),
        ("hot-pixel positions", len(hot)),
        ("cosmic-ray candidates", len(cands)),
        ("candidate rate", f"{len(cands)/nf:.2f} / frame"),
        ("STREAKS (aniso≥2)", len(streaks)),
        ("noise floor 1st/last third", f"{avg(lp, slice(0,t)):.0f} → {avg(lp, slice(2*t,nf)):.0f} lit px"),
        ("JPEG size 1st/last 5", f"{np.mean([p['kb'] for p in per[:5]]):.0f} → {np.mean([p['kb'] for p in per[-5:]]):.0f} KB"),
    ]
    rows = "\n".join(f"<tr><td>{k}</td><td><b>{v}</b></td></tr>" for k, v in stats)
    streak_rows = "\n".join(
        f"<li>({h['cx']:.0f},{h['cy']:.0f}) peak={h['peak']} npix={h['npix']} "
        f"aniso={h['aniso']} len~{h['length']}px</li>" for h in streaks[:20]) or "<li>none yet</li>"

    has = lambda p: os.path.exists(os.path.join(d, p))
    def imgblock(p, cap):
        return f'<figure><img src="{p}"><figcaption>{cap}</figcaption></figure>' if has(p) else ""
    html = f"""<!doctype html><meta charset="utf-8">
<title>Muon night report — {os.path.basename(d.rstrip('/'))}</title>
<style>
 body{{background:#111;color:#ddd;font:15px/1.5 system-ui,sans-serif;margin:24px;max-width:1100px}}
 h1{{color:#fff}} a{{color:#6cc8ff}}
 table{{border-collapse:collapse;margin:12px 0}} td{{border:1px solid #333;padding:4px 12px}}
 figure{{margin:18px 0}} img{{max-width:100%;border:1px solid #333;background:#000}}
 figcaption{{color:#999;font-size:13px;margin-top:4px}}
 .muted{{color:#888}}
</style>
<h1>Muon night report</h1>
<p class=muted>batch <code>{os.path.basename(d.rstrip('/'))}</code> &middot;
 generated {datetime.datetime.now():%Y-%m-%d %H:%M}</p>
<table>{rows}</table>
<h2>Best streak candidates (the money shots)</h2><ul>{streak_rows}</ul>
{imgblock('fig_timeline.png','Events &amp; noise floor over the night — a rising trend means the sensor warmed up.')}
{imgblock('fig_heatmap.png','Where hits landed. Tight bright spots recurring = hot pixels; smooth spread = random cosmic rays.')}
{imgblock('stack_max_boost.jpg','Hyper-exposure: every hit from every frame, max-projected into one image (brightness-boosted).')}
{imgblock('contact_sheet.png','Top candidates, streaks first.')}
"""
    out = os.path.join(d, "report.html")
    open(out, "w").write(html)
    print(f"{nf} frames | {len(cands)} candidates | {len(streaks)} streaks | {len(hot)} hot px")
    print(os.path.abspath(out))

if __name__ == "__main__":
    main()
