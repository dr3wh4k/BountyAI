"""Scheduled loopback-only synthetic lab check. No configurable network target."""
import json, os, tempfile, urllib.request
from pathlib import Path
from .core import NoRedirect
LAB_URL="http://127.0.0.1:8081/"
def collect(directory=Path("/lab-outbox")):
    # Only the built-in lab is reachable using the fixed loopback endpoint.
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with opener.open(LAB_URL,timeout=3) as response:
        if response.status!=200 or response.headers.get("X-Lab-Synthetic")!="yes":
            raise ValueError("Expected the built-in synthetic lab.")
        selected=("Content-Type","X-Lab-Synthetic","Content-Security-Policy","X-Content-Type-Options")
        body="HTTP/1.1 200 OK\n"+"\n".join(f"{key}: {response.headers[key]}" for key in selected if key in response.headers)+"\n\nSynthetic lab response."
    payload={"schema":1,"program_id":1,"asset":"lab.local","title":"Scheduled synthetic lab header observation",
             "body":body,"source":"Built-in loopback lab healthcheck","authorized":True,"cloud":False,
             "claude_authorized":False,"summary":""}
    directory.mkdir(exist_ok=True)
    name=None
    try:
        with tempfile.NamedTemporaryFile("w",dir=directory,suffix=".tmp",delete=False) as f:
            name=f.name; json.dump(payload,f); f.flush(); os.fsync(f.fileno())
        os.replace(name,directory/"lab-observation.json")
    finally:
        if name and os.path.exists(name): os.unlink(name)
if __name__=="__main__": collect()
