import time, json
from sony import call
last=None
end=time.time()+75
print("Polling for 75s — rotate the dial slowly...", flush=True)
while time.time()<end:
    try:
        d=call("getEvent",[False],"1.1")
        res=d.get("result") or []
        em=ss=iso=None
        for s in res:
            if isinstance(s,dict):
                if s.get("type")=="exposureMode": em=(s.get("currentExposureMode"), s.get("exposureModeCandidates"))
                if s.get("type")=="shutterSpeed": ss=(s.get("currentShutterSpeed"), len(s.get("shutterSpeedCandidates") or []))
                if s.get("type")=="isoSpeedRate": iso=(s.get("currentIsoSpeedRate"), len(s.get("isoSpeedRateCandidates") or []))
        cur=(em,ss,iso)
        if cur!=last:
            print(time.strftime("%H:%M:%S"), "mode=",em, "| shutter=",ss, "| iso=",iso, flush=True)
            last=cur
    except Exception as e:
        print("err",e, flush=True)
    time.sleep(1.5)
print("done", flush=True)
