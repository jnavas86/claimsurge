"""The sample photos a policyholder picks from, as if they were on their phone. Made up and AI-generated.

Each sample home has its own, in data\\images\\<claim number>. A few are offered only once the app asks for them.
Uploading your own isn't built.
"""

from pathlib import Path

from app import sample_data
from app.connector import imagery


def sample_photos(policy_id: str) -> list[dict]:
    """The photos to pick from with the first answer: a name for each one's address, and what it shows."""
    return _listed(policy_id, "photos")


def all_photos(policy_id: str) -> list[dict]:
    """The photos of a home sent with the first answer or when asked for."""
    return [*sample_photos(policy_id), *_listed(policy_id, "later_photos")]


def why_unlivable_photos(policy_id: str) -> list[dict]:
    """Photos that show why the home can't be lived in, offered only once its policyholder says it can't."""
    return _listed(policy_id, "why_unlivable_photos")


def every_photo(policy_id: str) -> list[dict]:
    return [*all_photos(policy_id), *why_unlivable_photos(policy_id)]


def _listed(policy_id: str, key: str) -> list[dict]:
    claim = sample_data.sample_claims().get(policy_id, {})
    photos = [{"name": "photo_" + label.lower().replace(" ", "-"), "label": label} for label in claim.get(key, [])]
    return [photo for photo in photos if _file(policy_id, photo["name"]).is_file()]


def picture(policy_id: str, name: str, width: int) -> bytes | None:
    """One photo as a JPEG of that width, or None when there is no such photo or width."""
    known = width in imagery.WIDTHS and name in {photo["name"] for photo in every_photo(policy_id)}
    return imagery.resized(_file(policy_id, name), width) if known else None


def original(policy_id: str, name: str) -> bytes:
    """One photo at full size, for the evidence agent to read."""
    return _file(policy_id, name).read_bytes()


def version(policy_id: str, name: str) -> str:
    return imagery.digest(_file(policy_id, name))


def _file(policy_id: str, name: str) -> Path:
    return imagery.IMAGES / sample_data.claim_numbers()[policy_id] / f"{name}.jpg"
