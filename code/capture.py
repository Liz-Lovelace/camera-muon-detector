#!/usr/bin/env python3
"""Take long-exposure stills and download the full-res JPEGs.

Usage: python3 capture.py [N] [OUTDIR]
  N       number of frames (default 1)
  OUTDIR  directory to save into (default captures/); created if missing
"""
import sys, os, time, json, datetime, requests
from sony import call, CAM

OUTDIR = os.path.join(os.path.dirname(__file__), "captures")  # default; override via argv[2]

def take_one(timeout=90):
    body = {"method":"actTakePicture","params":[],"id":1,"version":"1.0"}
    urls = None
    try:
        r = requests.post(CAM, data=json.dumps(body), timeout=timeout).json()
    except requests.exceptions.Timeout:
        r = {"error":[40403,"client-timeout"]}
    if "result" in r:
        urls = r["result"][0]
    elif r.get("error",[None])[0] == 40403:
        # long exposure in progress -> poll awaitTakePicture
        for _ in range(60):
            try:
                ar = requests.post(CAM, data=json.dumps(
                    {"method":"awaitTakePicture","params":[],"id":1,"version":"1.0"}),
                    timeout=timeout).json()
            except requests.exceptions.Timeout:
                continue
            if "result" in ar:
                urls = ar["result"][0]; break
            if ar.get("error",[None])[0] != 40403:
                raise RuntimeError(f"awaitTakePicture error: {ar}")
            time.sleep(1)
    else:
        raise RuntimeError(f"actTakePicture error: {r}")
    if not urls:
        raise RuntimeError("no postview url returned")
    return urls

def download(url, outdir=OUTDIR):
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    fn = os.path.join(outdir, f"muon_{ts}.jpg")
    with requests.get(url, stream=True, timeout=60) as resp:
        resp.raise_for_status()
        with open(fn,"wb") as f:
            for chunk in resp.iter_content(8192):
                f.write(chunk)
    return fn

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv)>1 else 1
    outdir = sys.argv[2] if len(sys.argv)>2 else OUTDIR
    os.makedirs(outdir, exist_ok=True)
    for i in range(n):
        t0=time.time()
        urls = take_one()
        fn = download(urls[0], outdir)
        sz = os.path.getsize(fn)
        print(f"[{i+1}/{n}] {fn}  {sz/1024:.0f} KB  ({time.time()-t0:.0f}s)", flush=True)
