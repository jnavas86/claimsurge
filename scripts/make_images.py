"""Make the made-up, AI-generated pictures for the 20 benchmark claims, and check they can be read.

Run from the repository root, after `az login`:
    .venv\\Scripts\\python.exe scripts\\make_images.py images --subscription "<name>" [--claims CS-2026-00417]
    .venv\\Scripts\\python.exe scripts\\make_images.py read --subscription "<name>"

`images` makes one "before" picture per home, then edits it for the aerial "after" and for each listed photo.
Pictures that already exist are kept. `read` asks the model chosen in task 3a for each home's aerial damage
level and writes reading-results.json. See data/images/README.md.
"""

import argparse
import asyncio
import base64
import io
import json
import re
import subprocess
import sys
import time
from pathlib import Path

from agent_framework import Agent, Content, Message
from agent_framework.foundry import FoundryChatClient
from azure.identity import AzureCliCredential, get_bearer_token_provider
from openai import OpenAI
from PIL import Image

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "spikes" / "task3a"))
# The reader is the one task 3a tested: same instructions, answer format and prices.
from damage_spike import IMAGE_MODEL, INSTRUCTIONS, DamageAssessment, call_cost, image_cost  # noqa: E402

IMAGES = ROOT / "data" / "images"
LOG = IMAGES / "generation-log.json"
RESULTS = IMAGES / "reading-results.json"
RESOURCE_GROUP = "rg-claimsurge"
READ_MODEL = "gpt-6-luna"
BUDGET_USD = 5.00
MAX_BYTES = 300_000

# What each home looks like before the storm.
HOMES = {
    "00417": "single-story house with a gray asphalt shingle hip roof, pale yellow stucco walls, an attached "
             "one-car garage, a concrete driveway, two palm trees and a wooden back fence",
    "00432": "single-story ranch house with a brown shingle gable roof, light blue siding, a small front porch, "
             "a gravel driveway and a large oak tree",
    "00433": "single-story house with a dark gray shingle hip roof, cream stucco walls, a two-car garage and "
             "young palm trees",
    "00434": "single-story waterfront house with a weathered tan shingle gable roof, white siding, a wooden deck "
             "and a concrete seawall along a canal behind it",
    "00435": "single-story 1960s block house with a low reddish-brown shingle gable roof, mint green walls, a "
             "carport and a driveway",
    "00436": "large single-story L-shaped house with a charcoal shingle hip roof, beige stucco walls, a two-car "
             "garage and a screened back patio",
    "00437": "small single-story cottage with a light gray shingle gable roof, coral pink walls and a short "
             "shell driveway",
    "00438": "single-story modern house with a black shingle hip roof, white stucco walls, white gutters and a "
             "two-car garage",
    "00439": "single-story house with a tan shingle hip roof, peach stucco walls, a screened pool enclosure "
             "behind it and a long wooden privacy fence along the back yard",
    "00440": "single-story house with a slate blue shingle gable roof, gray siding, white shutters and side "
             "windows",
    "00441": "single-story house with a brown shingle hip roof, sand-colored stucco walls and a brick chimney",
    "00442": "single-story house with a weathered gray shingle gable roof, sage green siding, white trim and a "
             "front porch",
    "00443": "single-story house with a green-gray shingle gable roof, ivory walls and an attached garage with "
             "its own gable roof",
    "00444": "single-story house with a dark brown shingle hip roof, light gray stucco walls and a tiled patio "
             "in the back yard",
    "00445": "small single-story house with a faded red-brown shingle gable roof, white block walls and a "
             "chain-link fence",
    "00446": "single-story house with a tan shingle gable roof, olive green siding, a two-car garage and a "
             "backyard shed",
    "00447": "single-story house with a medium gray shingle hip roof, light yellow siding, a red front door "
             "and two shrubs",
    "00448": "large single-story house with a dark charcoal shingle gable roof, red brick walls, white trim and "
             "a two-car garage",
    "00449": "single-story house with a brown architectural shingle hip roof, pale blue stucco walls, a paver "
             "driveway and hedges",
    "00450": "single-story house with a light brown shingle gable roof, terracotta stucco walls, a covered back "
             "porch and three palm trees",
}

BEFORE = (
    "A realistic drone photograph taken on a sunny day, looking down at a steep angle at a {home}, in coastal "
    "Florida. Every roof slope, front and back, is visible and fully intact. The whole house and yard are in frame."
)
NOTHING_ELSE = " No people, no animals, no vehicles, no text, no house numbers, no signs."
AFTER = (
    "This is the same house the day after a hurricane, photographed from exactly the same spot. Keep the camera "
    "angle, framing, house shape, walls, windows, colors, driveway, trees and lot as they are, changing only what "
    "is described. The sky is overcast and the ground is wet. Storm damage, {level}: {brief}"
)
LEVEL_WORDS = {
    "none": "none at all. The roof and walls are completely intact.",
    "minor": "minor only. Everything not described here is intact.",
    "major": "major. All walls are still standing.",
    "destroyed": "total. The inside of the house is open to the sky.",
}
# Where the aerial picture has to agree with what the policyholder or a photo reports.
AFTER_EXTRA = {
    "00417": " The missing roof covering is on the back slope.",
    "00432": " The house is flattened: most outside walls are knocked down and only a few short broken stubs and "
             "corners still stand. The front wall has fallen outward, the porch is gone and the roof structure "
             "lies on the ground.",
    "00434": " The house is broken apart: most outside walls are knocked down or washed out and only a few short "
             "broken stubs and corners still stand. The roof lies in pieces on the ground, and a line of debris "
             "lies well inland from the house.",
    "00435": " The front slope is bare decking with a blue tarp partly attached.",
    "00438": " The missing shingles are on one side slope and that side's gutter hangs loose.",
    "00443": " The damage is on the garage roof.",
    "00445": " The damage is on one roof slope only.",
    "00446": " The damage is on one roof slope only.",
    "00447": " The damage is on one roof slope only.",
    "00448": " The damage is on one roof slope only; the other slopes are intact.",
    "00449": " A large blue tarp covers most of the rear slope.",
}
OUTSIDE = (
    "Two drone photographs of one house: the first before a hurricane, the second the day after. Make a new, "
    "different photograph of this same house the day after: a realistic phone photo taken at eye level from the "
    "ground, by the homeowner. It must clearly be the same house: same roof shape and shingle color, same wall "
    "color, windows, doors, garage, driveway, trees and fence. The damage and debris match the second image: the "
    "same places on the roof are damaged, to the same extent, and the same kind of debris lies in the yard. "
    "Overcast sky, wet ground. The picture is titled '{name}' and shows: {shows}."
)
INSIDE = (
    "The image is a drone photograph of a house before a hurricane. Make a realistic phone photo taken indoors, "
    "inside this same house, the day after the hurricane, by the homeowner. It is a modest Florida home. Where a "
    "window shows outside, the view matches this house's yard and wall color, under an overcast sky. The picture "
    "is titled '{name}' and shows: {shows}."
)
INSIDE_WORDS = ("living room", "bedroom", "kitchen", "dining", "hallway")
# Extra direction for photos the short brief does not pin down.
PHOTO_EXTRA = {
    ("00417", "Roof from the back yard"): " Taken in the back yard, so the back slope faces the camera.",
    ("00432", "Front of the home"): " Taken from the front yard. The front wall lies flat on the ground outside the "
                                    "house, the porch is gone and the fallen roof structure rests on the ground.",
    ("00432", "From the back yard"): " Taken in the back yard. The house behind is wrecked exactly as in the second "
                                     "image: no roof section is left standing, only the few short broken walls seen "
                                     "there still rise from the floor slab.",
    ("00434", "From the seawall"): " Taken from behind the house by someone standing on the concrete seawall at the "
                                   "water's edge and looking inland. The seawall and the water's edge fill the "
                                   "foreground. The house behind is wrecked exactly as in the second image: no roof "
                                   "is left standing anywhere, only a few short broken wall stubs rise from the "
                                   "floor slab, the roof pieces lie on the ground, and the line of debris lies far "
                                   "beyond the house.",
    ("00440", "Front side window"): " A close-up taken in the side yard, a few steps from the right-hand side wall, "
                                    "so that one window fills the middle of the frame with gray lap siding around it: "
                                    "the side window nearest the front of the house, with the same white frame as in "
                                    "the other pictures. Its glass is clearly cracked, with several long jagged cracks "
                                    "running across the pane. The glass stays in the frame.",
    ("00440", "Back side window"): " A close-up taken in the side yard, a few steps from the right-hand side wall, so "
                                   "that one window fills the middle of the frame with gray lap siding around it: the "
                                   "side window nearest the back of the house, by the screened patio, with the same "
                                   "white frame as in the other pictures. Its glass is clearly broken by one impact: a "
                                   "star-shaped break with cracks spreading out to the frame. The glass stays in the "
                                   "frame.",
}


def az(*args, subscription):
    command = ["az", *args, "--subscription", subscription, "-o", "json"]
    result = subprocess.run(command, capture_output=True, text=True, check=True, shell=sys.platform == "win32")
    return json.loads(result.stdout)


def connect(subscription):
    tenant = az("account", "show", subscription=subscription)["tenantId"]
    account = az("cognitiveservices", "account", "list", "-g", RESOURCE_GROUP, subscription=subscription)[0]["name"]
    return account, AzureCliCredential(tenant_id=tenant, process_timeout=60)


def load_log():
    return json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else []


def total_spent():
    reads = json.loads(RESULTS.read_text(encoding="utf-8"))["all_runs_usd"] if RESULTS.exists() else 0
    return sum(entry["usd"] for entry in load_log()) + reads


def save_small(data, target):
    image = Image.open(io.BytesIO(data)).convert("RGB")
    for quality in range(85, 30, -5):
        buffer = io.BytesIO()
        image.save(buffer, "JPEG", quality=quality, optimize=True, progressive=True,
                   comment=b"Made up. AI-generated with gpt-image-2.5-sunburst. Not a real home.")
        if buffer.tell() <= MAX_BYTES:
            target.write_bytes(buffer.getvalue())
            return quality
    raise SystemExit(f"{target.name} does not fit under {MAX_BYTES} bytes")


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def jobs(claim):
    """(file name, pictures to edit from, prompt) for one claim, the before picture first."""
    number = claim["claim_id"][-5:]
    level = claim["aerial_damage_level"]
    brief = claim["aerial_brief"] + AFTER_EXTRA.get(number, "")
    yield "aerial_before", [], BEFORE.format(home=HOMES[number])
    yield "aerial_after", ["aerial_before"], AFTER.format(level=LEVEL_WORDS[level], brief=brief)
    for photo in claim["photos"]:
        inside = any(word in photo["name"].lower() for word in INSIDE_WORDS)
        template = INSIDE if inside else OUTSIDE
        prompt = template.format(name=photo["name"], shows=photo["shows"]) + PHOTO_EXTRA.get((number, photo["name"]), "")
        sources = ["aerial_before"] if inside else ["aerial_before", "aerial_after"]
        yield "photo_" + slug(photo["name"]), sources, prompt


def make_images(subscription, claims, only):
    account, credential = connect(subscription)
    client = OpenAI(
        base_url=f"https://{account}.openai.azure.com/openai/v1/",
        api_key=get_bearer_token_provider(credential, "https://ai.azure.com/.default"),
        max_retries=6,
        timeout=300,
    )
    for claim in claims:
        folder = IMAGES / claim["claim_id"]
        folder.mkdir(parents=True, exist_ok=True)
        for name, sources, prompt in jobs(claim):
            target = folder / f"{name}.jpg"
            key = f"{claim['claim_id']}/{name}"
            if (only and key not in only) or (not only and target.exists()):
                continue
            log = load_log()
            dearest = max((entry["usd"] for entry in log), default=0.03)
            if total_spent() + 1.5 * dearest > BUDGET_USD:
                raise SystemExit(f"Stopping: ${total_spent():.2f} spent, the next picture could pass ${BUDGET_USD:.2f}.")

            options = dict(model=IMAGE_MODEL, prompt=prompt + NOTHING_ELSE, size="1024x1024", quality="medium",
                           output_format="jpeg", output_compression=95)
            start = time.perf_counter()
            if sources:
                images = [(f"{source}.jpg", (folder / f"{source}.jpg").read_bytes(), "image/jpeg")
                          for source in sources]
                result = client.images.edit(image=images, **options)
            else:
                result = client.images.generate(**options)
            seconds = time.perf_counter() - start

            usd = image_cost(result.usage)
            saved_quality = save_small(base64.b64decode(result.data[0].b64_json), target)
            log.append({"picture": key, "made_from": [f"{claim['claim_id']}/{source}" for source in sources],
                        "prompt": options["prompt"], "seconds": round(seconds, 1), "jpeg_quality": saved_quality,
                        "bytes": target.stat().st_size, "usage": result.usage.model_dump(), "usd": round(usd, 4)})
            LOG.write_text(json.dumps(log, indent=1), encoding="utf-8")
            print(f"{key}: {seconds:.0f} s, ${usd:.3f}, {target.stat().st_size // 1000} KB, "
                  f"total so far ${total_spent():.2f}", flush=True)
            time.sleep(max(0, 31 - seconds))  # the deployment allows 2 requests a minute


async def read(subscription, claims, runs):
    account, credential = connect(subscription)
    project = az("resource", "list", "-g", RESOURCE_GROUP, "--resource-type",
                 "Microsoft.CognitiveServices/accounts/projects", subscription=subscription)[0]["name"].split("/")[-1]
    agent = Agent(
        client=FoundryChatClient(
            project_endpoint=f"https://{account}.services.ai.azure.com/api/projects/{project}",
            model=READ_MODEL, credential=credential,
        ),
        name="DamageAgent",
        instructions=INSTRUCTIONS,
        default_options={
            "response_format": DamageAssessment, "reasoning": {"effort": "medium"},
            "prompt_cache_options": {"mode": "explicit"}, "store": False,
        },
    )
    previous = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() else {}
    calls = []
    for run in range(1, runs + 1):
        for claim in claims:
            folder = IMAGES / claim["claim_id"]
            contents = []
            for text, name in (("Before the hurricane:", "aerial_before"), ("After the hurricane:", "aerial_after")):
                contents.append(Content.from_text(text=text))
                contents.append(Content.from_data(data=(folder / f"{name}.jpg").read_bytes(), media_type="image/jpeg"))
            if total_spent() + sum(c["usd"] for c in calls) > BUDGET_USD - 0.01:
                raise SystemExit("Stopping: the spending limit is reached.")
            response = await agent.run(Message(role="user", contents=contents))
            usage = response.usage_details or {}
            answer = response.value
            expected = claim["aerial_damage_level"]
            calls.append({"claim_id": claim["claim_id"], "run": run, "expected": expected,
                          "level": answer.damage_level, "confidence": answer.confidence, "reason": answer.reason,
                          "usd": call_cost(READ_MODEL, usage)})
            mark = "" if answer.damage_level == expected else "  MISS"
            print(f"run {run} {claim['claim_id']}: expected {expected}, read {answer.damage_level} "
                  f"{answer.confidence:.2f}{mark}", flush=True)
            await asyncio.sleep((usage.get("total_token_count", 0)) * 60 / 40_000)

    # Readings are never thrown away: a claim read again moves its older readings to "earlier_calls".
    read_now = {c["claim_id"] for c in calls}
    old = previous.get("calls", [])
    current = sorted([c for c in old if c["claim_id"] not in read_now] + calls,
                     key=lambda c: (c["run"], c["claim_id"]))
    RESULTS.write_text(json.dumps({
        "note": "Readings of made-up, AI-generated pictures.", "date": time.strftime("%Y-%m-%d"), "model": READ_MODEL,
        "reasoning_effort": "medium",
        "all_runs_usd": previous.get("all_runs_usd", 0) + sum(c["usd"] for c in calls), "calls": current,
        "earlier_calls": previous.get("earlier_calls", []) + [c for c in old if c["claim_id"] in read_now],
    }, indent=1), encoding="utf-8")
    for label, rows in (("This time", calls), ("All claims now", current)):
        right = sum(c["level"] == c["expected"] for c in rows)
        print(f"{label}: {right} of {len(rows)} readings right.")
    print(f"Total spent ${total_spent():.2f}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["images", "read"])
    parser.add_argument("--subscription", required=True, help="Azure subscription name")
    parser.add_argument("--claims", nargs="*", help="only these claim IDs")
    parser.add_argument("--only", nargs="*", help="images: remake just these, e.g. CS-2026-00417/aerial_after")
    parser.add_argument("--runs", type=int, default=3, help="read: times each claim is read")
    args = parser.parse_args()

    claims = json.loads((ROOT / "data" / "image-briefs.json").read_text(encoding="utf-8"))["claims"]
    if args.claims:
        claims = [c for c in claims if c["claim_id"] in args.claims]
    if args.step == "images":
        make_images(args.subscription, claims, args.only)
    else:
        asyncio.run(read(args.subscription, claims, args.runs))


if __name__ == "__main__":
    main()
