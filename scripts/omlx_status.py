#!/usr/bin/env python3
"""Mostra se cada modelo do oMLX está carregado e o footprint do servidor."""
import json, os, subprocess, urllib.request

key = open(os.path.expanduser("~/.local-llm/omlx.key")).read().strip()
try:
    req = urllib.request.Request("http://127.0.0.1:8000/v1/models/status",
                                 headers={"Authorization": f"Bearer {key}"})
    d = json.load(urllib.request.urlopen(req, timeout=3))
    for m in d["models"]:
        print(f"  {m['id']}: {'CARREGADO' if m['loaded'] else 'descarregado'}")
except OSError:
    print("  API do oMLX não respondeu")
pid = subprocess.run(["pgrep", "-x", "omlx-server"], capture_output=True, text=True).stdout.split()
if pid:
    fp = subprocess.run(["footprint", "-p", pid[0]], capture_output=True, text=True).stdout.splitlines()
    print("  " + (fp[1].split("Footprint:")[-1].split("(")[0].strip() if len(fp) > 1 else "?") + " em uso pelo oMLX")
