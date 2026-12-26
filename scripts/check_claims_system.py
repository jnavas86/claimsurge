"""Reads the policies and writes a claim, a decision and a payment request through the connector, without a key.

check-azure.ps1 runs it on this computer and inside the web app. It removes what it wrote and prints one line
that starts with OK or ERROR.
"""

import os
import subprocess
import sys
import uuid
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
    from app import sample_data
    from app.connector import APPROVED, connect

    claims = connect()
    if claims is None:
        raise RuntimeError("COSMOS_ENDPOINT is not set")
    sample_data.load(claims)
    policies = claims.policies()
    expected = len(sample_data.policies())
    if len(policies) != expected:
        raise RuntimeError(f"{len(policies)} policies, expected {expected}")

    claim_id = f"SETUP-CHECK-{uuid.uuid4().hex[:8]}"
    try:
        claims.file_claim(claim_id, policy_id=policies[0]["policy_id"], loss_date="2026-10-08", description="Setup check")
        decision = claims.record_decision(claim_id, outcome=APPROVED, amount=1, adjuster="Setup check")
        claims.request_payment(claim_id, decision["id"])
        [mine] = [claim for claim in claims.claims() if claim["claim_id"] == claim_id]
        if not (len(mine["decisions"]) == len(mine["payment_requests"]) == 1):
            raise RuntimeError("the decision or the payment request didn't come back")
    finally:
        claims.remove_claim(claim_id)
    return f"read {len(policies)} policies; wrote, read back and removed a claim, a decision and a payment request"


if os.environ.get("WEBSITE_SITE_NAME") and "--in-app" not in sys.argv:
    run_in_web_app()
else:
    try:
        print(f"OK {check()}")
    except Exception as error:
        print(f"ERROR {type(error).__name__}: {' '.join(str(error).split())}"[:600])
