#!/usr/bin/env python3
"""Resilient long-duration capture for overnight muon runs.

Captures frames for a target duration, surviving network blips, camera sleep,
and WiFi drops: any per-frame failure is caught, logged, and recovered from
(ping -> reconnect WiFi -> startRecMode -> reapply settings) without killing
the run. Handles SIGINT/SIGTERM gracefully (finishes cleanly, writes DONE).

Log tags (for the monitor to grep): FRAME (every frame, quiet),
HEARTBEAT (every N frames), ERROR, RECOVER, DONE.

Usage: python3 longrun.py OUTDIR HOURS [heartbeat_every]
"""
import sys, os, time, datetime, subprocess, signal
import requests
from sony import call, CAM
from capture import take_one, download

OUTDIR = sys.argv[1] if len(sys.argv) > 1 else "captures/batch3"
HOURS = float(sys.argv[2]) if len(sys.argv) > 2 else 15.0
HEARTBEAT_EVERY = int(sys.argv[3]) if len(sys.argv) > 3 else 20

# Camera WiFi AP credentials (printed on the camera). Set via environment:
#   export MUON_CAM_SSID="DIRECT-XXXX:DSC-HX400"
#   export MUON_CAM_PW="********"
SSID = os.environ.get("MUON_CAM_SSID", "DIRECT-XXXX:DSC-HX400")
PW = os.environ.get("MUON_CAM_PW", "")
IFACE = os.environ.get("MUON_CAM_IFACE", "wlo1")

_stop = False
def _handle(sig, frame):
    global _stop
    _stop = True
    log(f"signal {sig} received -> will stop after current frame")
signal.signal(signal.SIGINT, _handle)
signal.signal(signal.SIGTERM, _handle)

def log(msg):
    print(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {msg}", flush=True)

def camera_up():
    return subprocess.run(["ping", "-c1", "-W2", "192.168.122.1"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0

def reconnect_wifi():
    subprocess.run(["nmcli", "dev", "wifi", "connect", SSID, "password", PW,
                    "ifname", IFACE], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def apply_settings():
    """Re-arm rec mode and full-res postview. Shutter/ISO/Manual ride the dial
    and persist, but we try to set them too; ignore 'not available' errors."""
    call("startRecMode")
    time.sleep(2)
    for m, p in [("setPostviewImageSize", ["Original"]),
                 ("setShutterSpeed", ['30"']),
                 ("setIsoSpeedRate", ["80"])]:
        try:
            call(m, p)
        except Exception:
            pass

def recover(failnum):
    log(f"RECOVER attempt (consecutive failures: {failnum})")
    try:
        if not camera_up():
            log("RECOVER camera unreachable -> reconnecting WiFi")
            reconnect_wifi()
            time.sleep(5)
        apply_settings()
        log("RECOVER settings reapplied")
    except Exception as e:
        log(f"RECOVER step failed: {e}")

def main():
    if not PW:
        sys.exit("ERROR: no camera WiFi password set. Export MUON_CAM_PW (and "
                 "MUON_CAM_SSID if it differs from the default) before an "
                 "unattended run, or auto-reconnect can't recover a dropped "
                 "link. The SSID/password are printed on the camera.")
    os.makedirs(OUTDIR, exist_ok=True)
    log(f"START longrun -> {OUTDIR}  target {HOURS}h  heartbeat/{HEARTBEAT_EVERY}")
    try:
        apply_settings()
    except Exception as e:
        log(f"ERROR initial apply_settings: {e}")
        recover(0)
    t_end = time.time() + HOURS * 3600
    i = 0
    fails = 0
    while not _stop and time.time() < t_end:
        t0 = time.time()
        try:
            urls = take_one(timeout=120)
            fn = download(urls[0], OUTDIR)
            i += 1
            fails = 0
            sz = os.path.getsize(fn) / 1024
            log(f"FRAME {i} {os.path.basename(fn)} {sz:.0f}KB {time.time()-t0:.0f}s")
            if i % HEARTBEAT_EVERY == 0:
                hrs = (time.time() - (t_end - HOURS * 3600)) / 3600
                log(f"HEARTBEAT {i} frames captured, last {sz:.0f}KB/{time.time()-t0:.0f}s, "
                    f"{hrs:.1f}h elapsed, ~{(t_end-time.time())/3600:.1f}h left")
        except Exception as e:
            fails += 1
            log(f"ERROR frame failed (#{fails}): {e}")
            recover(fails)
            # backoff grows with consecutive failures, capped
            time.sleep(min(120, 5 * fails))
            if fails and fails % 30 == 0:
                log("ERROR persistent failures -> backing off 300s")
                time.sleep(300)
    log(f"DONE captured {i} frames (stopped={'signal' if _stop else 'duration'})")

if __name__ == "__main__":
    main()
