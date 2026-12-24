"""Runs inside the web app: calls the model once with the app's own identity, without a key.

scripts/check-azure.ps1 sends this to the web app. It prints one line that starts with OK or ERROR.
"""
import json
import os
import urllib.request


def fetch_json(url, headers, data=None):
    request = urllib.request.Request(url, headers=headers, data=data)
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


try:
    token = fetch_json(
        os.environ["IDENTITY_ENDPOINT"] + "?resource=https://ai.azure.com&api-version=2019-08-01",
        {"X-IDENTITY-HEADER": os.environ["IDENTITY_HEADER"]},
    )["access_token"]
    reply = fetch_json(
        os.environ["FOUNDRY_PROJECT_ENDPOINT"] + "/openai/v1/responses",
        {"Authorization": "Bearer " + token, "Content-Type": "application/json"},
        json.dumps({"model": os.environ["FOUNDRY_MODEL"], "input": "Reply with the single word OK."}).encode(),
    )
    text = " ".join(
        part["text"]
        for item in reply["output"] if item["type"] == "message"
        for part in item["content"] if part["type"] == "output_text"
    )
    print(f"OK '{text}' from {reply['model']}, {reply['usage']['total_tokens']} tokens")
except Exception as error:
    detail = error.read().decode(errors="replace") if hasattr(error, "read") else ""
    print(f"ERROR {type(error).__name__}: {error} {detail}"[:600])
