#!/usr/bin/env python3
import sys, json, requests

CAM = "http://192.168.122.1:8080/sony/camera"

def call(method, params=None, version="1.0", endpoint=CAM, _id=1):
    body = {"method": method, "params": params or [], "id": _id, "version": version}
    r = requests.post(endpoint, data=json.dumps(body), timeout=30)
    return r.json()

if __name__ == "__main__":
    method = sys.argv[1]
    params = json.loads(sys.argv[2]) if len(sys.argv) > 2 else []
    version = sys.argv[3] if len(sys.argv) > 3 else "1.0"
    print(json.dumps(call(method, params, version), indent=2))
