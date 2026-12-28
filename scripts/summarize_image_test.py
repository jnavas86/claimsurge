"""Counts the image test for the results view: the evidence agent's reading of the house's damage on the made-up
pictures, against the level each was planted with. Reads docs/evaluation/checklist-results.json (task 11's scoring
runs) and data/image-briefs.json, and writes app/image_test.json, which goes to the web app. Only the counts and the
misses go there, not the answer key.

Run from the repository folder after the pictures are read again (--check only compares):
    .venv\\Scripts\\python.exe scripts\\summarize_image_test.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUMMARY = ROOT / "app" / "image_test.json"


def summarize() -> dict:
    scored = json.loads((ROOT / "docs" / "evaluation" / "checklist-results.json").read_text(encoding="utf-8"))
    briefs = json.loads((ROOT / "data" / "image-briefs.json").read_text(encoding="utf-8"))["claims"]
    planted = {claim["claim_id"]: claim["aerial_damage_level"] for claim in briefs}
    matched, unsure, misses, readings = 0, 0, [], 0
    for number, run in enumerate(scored["runs"], start=1):
        for claim_id, result in sorted(run["claims"].items()):
            readings += 1
            read = ((result.get("findings") or {}).get("dwelling") or {}).get("damage")
            if read in (None, "not_shown"):  # no answer, or no picture shows the house
                unsure += 1
            elif read == planted[claim_id]:
                matched += 1
            else:
                misses.append({"claim_id": claim_id, "planted": planted[claim_id], "read": read, "run": number})
    return {
        "note": "Made-up pictures with planted damage levels. Written by scripts/summarize_image_test.py.",
        "date": scored["date"],
        "model": scored["model"],
        "claims": len({claim_id for run in scored["runs"] for claim_id in run["claims"]}),
        "runs": len(scored["runs"]),
        "readings": readings,
        "matched": matched,
        "unsure": unsure,
        "misses": misses,
    }


if __name__ == "__main__":
    text = json.dumps(summarize(), indent=1) + "\n"
    if "--check" in sys.argv:
        if not SUMMARY.exists() or SUMMARY.read_text(encoding="utf-8") != text:
            raise SystemExit("app/image_test.json is out of date. Run scripts\\summarize_image_test.py.")
        print("app/image_test.json matches the scoring runs.")
    else:
        SUMMARY.write_text(text, encoding="utf-8", newline="\n")
        print(text)
