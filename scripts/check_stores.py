"""Runs the store checks (app\\store\\checks.py) on the real claims system and working store, without a key.

check-azure.ps1 runs it on this computer and inside the web app. It removes what it wrote and prints one line
that starts with OK or ERROR.
"""

import os
import subprocess
import sys
from pathlib import Path


def run_in_web_app() -> None:
    """Runs this file again with the running app's Python, folder and settings, so the app's identity is used."""
    for process in Path("/proc").glob("[0-9]*"):
        try:
            command = (process / "cmdline").read_bytes().decode().split("\0")
            if "app.main:app" not in command:
                continue
            settings = (process / "environ").read_bytes().decode().split("\0")
            env = dict(item.split("=", 1) for item in settings if "=" in item)
            folder = os.readlink(process / "cwd")
        except OSError:
            continue
        subprocess.run([command[0], __file__, "--in-app"], cwd=folder, env={**env, "PYTHONPATH": folder}, timeout=90)
        return
    print("ERROR no running app server found")


def check() -> str:
    sys.path.append(str(Path(__file__).resolve().parents[1]))  # the repository, when run from scripts\
    from app.connector import connect
    from app.store import checks, working_store

    claims, store = connect(), working_store.connect()
    if claims is None or store is None:
        raise RuntimeError("COSMOS_ENDPOINT is not set")
    return (
        f"{checks.check_claims_system(claims)}; {checks.check_working_store(store, claims)}; "
        f"{checks.check_policyholder_answers(store, claims)}; {checks.check_access_log(store)}; "
        f"{checks.check_results(store)}; {checks.check_model_use(store)}"
    )


if os.environ.get("WEBSITE_SITE_NAME") and "--in-app" not in sys.argv:
    run_in_web_app()
else:
    try:
        print(f"OK {check()}")
    except Exception as error:
        print(f"ERROR {type(error).__name__}: {' '.join(str(error).split())}"[:600])
