"""Everything known about one claim, gathered for its checklist."""

from dataclasses import dataclass, field

from app import sample_data, storm
from app.connector import imagery


@dataclass(frozen=True)
class Picture:
    name: str  # aerial_before, aerial_after, or the photo's own name
    label: str  # how the evidence agent is told what it is
    data: bytes  # JPEG, full size


@dataclass(frozen=True)
class ClaimFile:
    claim_id: str
    policy: dict
    km_from_storm_center: float
    storm: dict
    price_list: dict  # by code
    advances: dict
    confirmed: bool = False
    statement: str = ""
    livable: bool | None = None  # the policyholder's own answer
    estimate: dict | None = None
    uploads: list[dict] = field(default_factory=list)
    aerials: list[Picture] = field(default_factory=list)
    photos: list[Picture] = field(default_factory=list)

    def has_something_to_read(self) -> bool:
        return bool(self.aerials or self.photos or self.uploads or self.statement)

    def has_picture_after_the_storm(self) -> bool:
        return bool(self.photos) or any(picture.name == "aerial_after" for picture in self.aerials)


def submission(case: dict) -> dict:
    """What the policyholder sent for this case. For now it comes from the made-up sample claims."""
    return sample_data.sample_claim(case["case_id"]) or {}


def claim_file(case: dict) -> ClaimFile:
    sent = submission(case)
    aerials = [
        Picture(
            picture["name"],
            f"Picture from above, {picture['name'].removeprefix('aerial_')} the storm (taken {picture['taken']})",
            imagery.original(case["policy_id"], picture["name"]),
        )
        for picture in case["pictures"]
    ]
    photos = [
        Picture(name, f"Photo from the policyholder named \"{name}\"", sample_data.photo(case["case_id"], name))
        for name in sent.get("photos", [])
    ]
    return ClaimFile(
        claim_id=case["case_id"],
        policy=case["policy"],
        km_from_storm_center=case["km_from_storm_center"],
        storm=storm.load(),
        price_list=sample_data.price_list(),
        advances=sample_data.advance_schedule(),
        confirmed=bool(sent.get("policyholder_confirmed")),
        statement=sent.get("policyholder_statement", ""),
        livable=sent.get("says_home_is_livable"),
        estimate=sample_data.estimate(sent["estimate_id"]) if sent.get("estimate_id") else None,
        uploads=sent.get("uploads", []),
        aerials=aerials,
        photos=photos,
    )
