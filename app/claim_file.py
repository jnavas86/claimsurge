"""Everything known about one claim, gathered for its checklist."""

from dataclasses import dataclass, field

from app import photos, sample_data, storm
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
    closed: bool = False  # the policyholder reported no damage
    statement: str = ""
    livable: bool | None = None  # the policyholder's own answer
    no_photo: bool = False  # they have no photo of why the home can't be lived in
    estimate: dict | None = None
    uploads: list[dict] = field(default_factory=list)
    aerials: list[Picture] = field(default_factory=list)
    photos: list[Picture] = field(default_factory=list)

    def has_something_to_read(self) -> bool:
        return bool(self.aerials or self.photos or self.uploads or self.statement)

    def has_picture_after_the_storm(self) -> bool:
        return bool(self.photos) or any(picture.name == "aerial_after" for picture in self.aerials)


def claim_documents(case: dict) -> dict:
    """The statement, estimate and uploads that come with a confirmed claim, and nothing before that. They're
    made-up sample data, since no screen collects them, plus the notes the policyholder typed on their phone, which
    are treated exactly like uploaded files."""
    answer = case.get("answer") or {}
    if not answer.get("damaged"):
        return {}
    documents = sample_data.sample_claims().get(case["policy_id"], {})
    if notes := answer.get("notes"):
        documents = {**documents, "uploads": [*documents.get("uploads", []), *notes]}
    return documents


def inputs_read(case: dict) -> dict:
    """What the evidence agent reads on this case, to tell whether anything has arrived since it last did."""
    documents = claim_documents(case)
    sent = (case.get("answer") or {}).get("photos", [])
    return {
        "pictures": [picture["name"] for picture in [*case["pictures"], *sent]],
        "statement": documents.get("policyholder_statement", ""),
        "estimate": documents.get("estimate_id"),
        "uploads": [upload["name"] for upload in documents.get("uploads", [])],
    }


def claim_file(case: dict) -> ClaimFile:
    """The case's pictures from above and, once its policyholder has confirmed damage, their answer and the claim's
    documents."""
    answer = case.get("answer") or {}
    confirmed = bool(answer.get("damaged"))
    documents = claim_documents(case)
    aerials = [
        Picture(
            picture["name"],
            f"Picture from above, {picture['name'].removeprefix('aerial_')} the storm (taken {picture['taken']})",
            imagery.original(case["policy_id"], picture["name"]),
        )
        for picture in case["pictures"]
    ]
    chosen = [
        Picture(
            photo["name"],
            f"Photo from the policyholder named \"{photo['label']}\"",
            photos.original(case["policy_id"], photo["name"]),
        )
        for photo in answer.get("photos", [])
    ]
    return ClaimFile(
        claim_id=case["case_id"],
        policy=case["policy"],
        km_from_storm_center=case["km_from_storm_center"],
        storm=storm.load(),
        price_list=sample_data.price_list(),
        advances=sample_data.advance_schedule(),
        confirmed=confirmed,
        closed=answer.get("damaged") is False,
        livable=answer.get("livable"),
        no_photo=bool(answer.get("no_photo")),
        statement=documents.get("policyholder_statement", ""),
        estimate=sample_data.estimate(documents["estimate_id"]) if documents.get("estimate_id") else None,
        uploads=documents.get("uploads", []),
        aerials=aerials,
        photos=chosen,
    )
