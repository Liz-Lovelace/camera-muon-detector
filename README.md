# camera-muon-detector

Turning a **Sony Cyber-shot DSC-HX400** into a cosmic-ray detector — controlled
over WiFi, shooting long dark exposures, and finding the bright clusters and
streaks that muons (and other charged particles) leave when they pass through
the camera's CMOS sensor.

No special hardware: just the camera, a laptop on the camera's WiFi, and a dark
room. The sensor in the dark reads near-black; a charged particle dumps charge
directly in the silicon, lighting up a few pixels regardless of the colour
filter above them. Near-perpendicular hits make **dots**; grazing hits crossing
many pixels make **streaks** — the muon "money shots".

## The best tracks (one night, 458 frames)

![best candidate tracks](collage.png)

Each tile is a lossless, nearest-neighbour zoom of the raw pixels around a
candidate (peak value labelled). The clean white vertical/diagonal lines are
textbook muon tracks; white means the particle lit R, G *and* B pixels as it
crossed them. The two with coloured cores are **long tracks whose bright centre
bloomed** — not artifacts.

## The whole night in one frame ("hyper-exposure")

![composite max-projection](composite.png)

A max-projection of all 458 frames: every hit from the whole night stacked into
one image (brightness-boosted). Tight recurring spots are hot pixels; the
uniform faint scatter is genuine cosmic rays.

## What we found

Tilting the sensor toward vertical (its edge facing the sky) maximises grazing
muon tracks, exactly as predicted:

| sensor orientation | frames | streaks / frame |
|---|---|---|
| flat (lens up) | 16 | 0.000 |
| 45° | 50 | 0.020 |
| **vertical (edge to sky)** | 458 | **0.035** |

**Sanity check vs physics:** 458 × 30s = 229 min live exposure → ~133 one-off
candidate hits = **0.58 hits/min**. This 1/2.3" sensor is ~0.28 cm²; sea-level
muon flux is ~1 /cm²/min → expect ~0.28 muons/min. We see ~2× that, consistent
once you add the electrons/gammas/secondaries on top of muons. Order-of-
magnitude **consistent with genuine cosmic-ray origin**.

The overnight capture ran **8.8 h with zero errors** via a resilient loop that
auto-reconnects WiFi and recovers the camera on any hiccup.

## Camera control notes (Sony ScalarWebAPI)

- Laptop joins the camera's WiFi AP; control endpoint `http://192.168.122.1:8080/sony/camera`.
- Call `startRecMode` to unlock shooting. **Exposure mode is set by the physical
  dial, not the API** — must be on **M**.
- Long exposures: `actTakePicture` returns error 40403; poll `awaitTakePicture`.
- `setPostviewImageSize "Original"` downloads the full 17.9 MP JPEG (no RAW on
  this body). Long-Exposure-NR (camera menu only) makes a 30s shot cost ~70s.
- Settings used: Manual, 30", ISO 80, f/2.8.

## Code

Everything lives in [`code/`](code/). Quickstart:

```bash
# connect + configure (dial on M)
nmcli dev wifi connect "DIRECT-...:DSC-HX400" password '****' ifname wlo1
python3 code/sony.py startRecMode
python3 code/sony.py setPostviewImageSize '["Original"]'

# capture (one batch per orientation/config)
python3 code/longrun.py captures/mybatch 8      # resilient multi-hour run
# or: python3 code/capture.py 50 captures/mybatch

# analyse
python3 code/catalog.py  captures/mybatch        # cache hits (fast re-analysis)
python3 code/analyze.py  captures/mybatch        # hot pixels vs candidates, streaks
python3 code/stack.py    captures/mybatch        # hyper-exposure composite
python3 code/collage.py  captures/mybatch        # blocky candidate montage
python3 code/viewer.py   captures/mybatch        # interactive HTML explorer
# report.py needs scipy/matplotlib; see note below
```

| script | purpose |
|---|---|
| `sony.py` | JSON-RPC helper for the camera API |
| `capture.py` / `longrun.py` | take exposures; `longrun` is the resilient multi-hour version |
| `detect.py` | per-frame cluster finder; PCA-anisotropy streak test (`is_streak`) |
| `analyze.py` / `recur.py` | cross-frame hot-pixel vs cosmic-ray separation; recurrence-threshold study |
| `catalog.py` | cache every frame's hits to JSON for instant re-analysis |
| `compare.py` | side-by-side batch stats (e.g. flat vs tilted) |
| `stack.py` | max-projection "hyper-exposure" |
| `contact_sheet.py` / `collage.py` | candidate montages |
| `crops.py` / `rawcrop.py` | per-hit crops (`rawcrop` = lossless raw NxN) |
| `viewer.py` | self-contained zoomable HTML composite explorer |
| `graph.py` / `report.py` | event/noise-vs-time chart; full HTML report |
| `ssdp_discover.py` / `poll_dial.py` | one-off setup helpers (device discovery, dial probing) |

## Data

Raw frames are **not** committed (hundreds of MB; see `.gitignore`). Point the
scripts at your own `captures/<batch>/` directory, or regenerate with
`capture.py` / `longrun.py`. `report.py` uses scipy/matplotlib; the other
scripts deliberately avoid them (only need `numpy`, `Pillow`, `requests`).

## Findings, in one line

A $300 bridge camera in a dark room can see cosmic rays — and tilting it toward
vertical demonstrably catches more muon streaks. 🌌
