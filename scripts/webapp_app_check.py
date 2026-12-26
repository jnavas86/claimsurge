"""Run inside the web app by check-azure.ps1. Prints one line: OK ... or ERROR ...

From inside the web app there is no Microsoft sign-in in front, so this checks the app's own rules:
only signed-in visitors get the screens, and it refuses to start in local mode here.
"""

import os
import re
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

APP = "http://127.0.0.1:8000"
SIGNED_IN = {"x-ms-client-principal-id": "check-azure"}


def get(path, headers=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(APP + path, headers=headers or {}), timeout=10) as reply:
            return reply.status, reply.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, ""


def start_in_local_mode():
    """Loads the app again, exactly as the running server did, but with local mode on."""
    for process in Path("/proc").glob("[0-9]*"):
        try:
            command = (process / "cmdline").read_bytes().decode().split("\0")
            if "app.main:app" not in command:
                continue
            settings = (process / "environ").read_bytes().decode().split("\0")
            env = dict(item.split("=", 1) for item in settings if "=" in item)
            env["CLAIMSURGE_LOCAL_MODE"] = "1"
            return subprocess.run([command[0], "-c", "import app.main"], cwd=os.readlink(process / "cwd"),
                                  env=env, capture_output=True, text=True, timeout=60)
        except OSError:
            continue
    raise RuntimeError("no running app server found")


try:
    status, _ = get("/")
    assert status == 401, f"without sign-in the app answered {status}, expected 401"
    status, page = get("/", SIGNED_IN)
    assert status == 200 and "<title>ClaimSurge</title>" in page, f"signed in, no screens (status {status})"
    script = re.search(r'src="(/assets/[^"]+\.js)"', page)
    assert script and get(script[1], SIGNED_IN)[0] == 200, "the screens' script doesn't load"
    assert get("/api/roles", SIGNED_IN)[0] == 200, "the roles don't load"
    refusal = start_in_local_mode()
    assert refusal.returncode and "refuses to start" in refusal.stderr, f"local mode was not refused: {refusal.stderr[-300:]}"
    print("OK the screens load for signed-in visitors only, and local mode is refused here")
except Exception as error:
    print(f"ERROR {error}")
