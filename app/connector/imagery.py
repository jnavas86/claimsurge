"""The stand-in imagery source: aerial pictures of a home before and after the storm, where it has them.

It has them for the 20 sample homes only (data\\images\\<claim number>). Every picture is made up and
AI-generated, and each says so in its file comment.
"""

import hashlib
import io
from functools import cache, lru_cache
from pathlib import Path

from PIL import Image

from app import sample_data

IMAGES = Path(__file__).parents[2] / "data" / "images"
# The pictures of a home, and the made-up days they were taken, as on the approved design.
AERIALS = {"aerial_before": "2026-09-02", "aerial_after": "2026-10-09"}
# The widths a picture is sent in: the size the screens show it, and double that for sharp screens.
WIDTHS = (344, 688)
QUALITY = 75  # JPEG quality of the sent pictures


def pictures(policy_id: str) -> list[dict]:
    """The pictures the imagery source has of a home. Empty when it hasn't sent any."""
    return [{"name": name, "taken": taken} for name, taken in AERIALS.items() if _file(policy_id, name)]


def original(policy_id: str, name: str) -> bytes | None:
    """One picture as the source sent it, for the evidence agent to read."""
    path = _file(policy_id, name)
    return path.read_bytes() if path else None


def picture(policy_id: str, name: str, width: int) -> bytes | None:
    """One picture as a JPEG of that width, or None when there is no such picture or width."""
    path = _file(policy_id, name)
    return _resized(path, width) if path and width in WIDTHS else None


def version(policy_id: str, name: str) -> str | None:
    """A short text that changes when the picture does, so a browser can keep each version for good."""
    path = _file(policy_id, name)
    return _digest(path) if path else None


def _file(policy_id: str, name: str) -> Path | None:
    folder = sample_data.claim_numbers().get(policy_id)
    if folder is None or name not in AERIALS:
        return None
    path = IMAGES / folder / f"{name}.jpg"
    return path if path.is_file() else None


@cache
def _digest(path: Path) -> str:
    return hashlib.sha256(bytes([QUALITY]) + path.read_bytes()).hexdigest()[:12]


@lru_cache(maxsize=128)
def _resized(path: Path, width: int) -> bytes:
    with Image.open(path) as original:
        comment = original.info.get("comment", b"")
        height = round(original.height * width / original.width)
        smaller = original.convert("RGB").resize((width, height), Image.Resampling.LANCZOS)
    jpeg = io.BytesIO()
    smaller.save(jpeg, "JPEG", quality=QUALITY, optimize=True, progressive=True, comment=comment)
    return jpeg.getvalue()
