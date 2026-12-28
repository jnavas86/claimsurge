"""Run inside the web app by check-azure.ps1. Prints one line: OK ... or ERROR ...

From inside the web app there is no Microsoft sign-in in front, so this checks the app's own rules:
only signed-in visitors get the screens, and it refuses to start in local mode here. It also checks that
only the data the app reads was uploaded, so the benchmark answers aren't on the web app.
"""

import os
import re
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

APP = "http://127.0.0.1:8000"
SIGNED_IN = {"x-ms-client-principal-id": "check-azure"}
AS_POLICYHOLDER = {**SIGNED_IN, "x-claimsurge-person": "policyholder"}  # only she sees her phone view
DATA_FILES = {"policies.json", "storm.json", "benchmark-claims.json", "estimates.json", "price-list.json",
              "advance-schedule.json", "baseline-assumptions.json", "prepared-claims.json"}  # besides the pictures
PICTURES = ("images/CS-*/aerial_*.jpg", "images/CS-*/photo_*.jpg")


def get(path, headers=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(APP + path, headers=headers or {}), timeout=10) as reply:
            return reply.status, reply.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, ""


def app_server():
    """The running server's command, settings and folder."""
    for process in Path("/proc").glob("[0-9]*"):
        try:
            command = (process / "cmdline").read_bytes().decode().split("\0")
            if "app.main:app" not in command:
                continue
            settings = (process / "environ").read_bytes().decode().split("\0")
            env = dict(item.split("=", 1) for item in settings if "=" in item)
            return command, env, Path(os.readlink(process / "cwd"))
        except OSError:
            continue
    raise RuntimeError("no running app server found")


def start_in_local_mode():
    """Loads the app again, exactly as the running server did, but with local mode on."""
    command, env, folder = app_server()
    env["CLAIMSURGE_LOCAL_MODE"] = "1"
    return subprocess.run([command[0], "-c", "import app.main"], cwd=folder, env=env,
                          capture_output=True, text=True, timeout=60)


def extra_data_files():
    data = app_server()[2] / "data"
    return sorted(
        str(path.relative_to(data))
        for path in data.rglob("*")
        if path.is_file() and path.name not in DATA_FILES and not any(path.match(picture) for picture in PICTURES)
    )


try:
    status, _ = get("/")
    assert status == 401, f"without sign-in the app answered {status}, expected 401"
    status, page = get("/", SIGNED_IN)
    assert status == 200 and "<title>ClaimSurge</title>" in page, f"signed in, no screens (status {status})"
    script = re.search(r'src="(/assets/[^"]+\.js)"', page)
    assert script and get(script[1], SIGNED_IN)[0] == 200, "the screens' script doesn't load"
    request = urllib.request.Request(APP + script[1], headers={**SIGNED_IN, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(request, timeout=30) as reply:
        assert reply.headers["Content-Encoding"] == "gzip", "the screens' script isn't sent compressed"
    assert get("/api/roles", SIGNED_IN)[0] == 200, "the roles don't load"
    status, storm = get("/api/storm", SIGNED_IN)
    assert status == 200 and '"homes_in_path":129' in storm, f"the storm doesn't read (status {status})"
    status, _ = get("/api/policyholder", AS_POLICYHOLDER)
    assert status == 200, f"the policyholder's view doesn't read (status {status})"
    status, control = get("/api/demo/sample-answers", SIGNED_IN)
    assert status == 200 and '"connected":true' in control, f"the demo control has no evidence agent (status {status})"
    photo = urllib.request.Request(
        APP + "/api/policyholder/photos/photo_living-room-ceiling?width=344", headers=AS_POLICYHOLDER
    )
    with urllib.request.urlopen(photo, timeout=30) as reply:
        assert reply.headers["Content-Type"] == "image/jpeg", "a sample photo doesn't load"
    extra = extra_data_files()
    assert not extra, f"data files that shouldn't be on the web app: {extra[:5]}"
    assert (app_server()[2] / "data" / "prepared-claims.json").is_file(), "the claims prepared earlier aren't there"
    refusal = start_in_local_mode()
    assert refusal.returncode and "refuses to start" in refusal.stderr, f"local mode was not refused: {refusal.stderr[-300:]}"
    print("OK screens load compressed, for signed-in visitors only; local mode is refused; only the app's data is here; "
          "the demo control has its agent")
except Exception as error:
    print(f"ERROR {error}")
