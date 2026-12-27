"""The sample photos a policyholder picks from, as if they were on their phone. Made up and AI-generated.

Each sample home has its own, in data\\images\\<claim number>. Uploading your own isn't built.
"""

from pathlib import Path

from app import sample_data
from app.connector import imagery


def sample_photos(policy_id: str) -> list[dict]:
    """The photos there are of a home: a name for each one's address, and what it shows."""
    claim = sample_data.sample_claims().get(policy_id, {"photos": []})
    photos = [{"name": "photo_" + label.lower().replace(" ", "-"), "label": label} for label in claim["photos"]]
    return [photo for photo in photos if _file(policy_id, photo["name"]).is_file()]


def picture(policy_id: str, name: str, width: int) -> bytes | None:
    """One photo as a JPEG of that width, or None when there is no such photo or width."""
    known = width in imagery.WIDTHS and name in {photo["name"] for photo in sample_photos(policy_id)}
    return imagery.resized(_file(policy_id, name), width) if known else None


def original(policy_id: str, name: str) -> bytes:
    """One photo at full size, for the evidence agent to read."""
    return _file(policy_id, name).read_bytes()


def version(policy_id: str, name: str) -> str:
    return imagery.digest(_file(policy_id, name))


def _file(policy_id: str, name: str) -> Path:
    return imagery.IMAGES / sample_data.claim_numbers()[policy_id] / f"{name}.jpg"
