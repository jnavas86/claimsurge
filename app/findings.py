"""What the evidence agent reports about one claim: what the pictures and uploads show, and nothing else.

app/checklist.py turns these reports and the claim's records into the checklist. In each answer the description
comes before the verdict, so the agent writes down what it sees before it judges it.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

# The parts of a home a repair estimate can charge for. A picture has to show each of them damaged.
Part = Literal["roof", "inside the home", "gutters", "windows", "siding", "fence", "screen enclosure"]


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")  # strict structured output allows nothing else


class Dwelling(Answer):
    """The house only: fences, sheds, screens and other structures are reported apart."""

    seen: str
    damage: Literal["none", "minor", "major", "destroyed", "not_shown"]


class OtherStructure(Answer):
    structure: str
    damage: str


class Photo(Answer):
    name: str
    seen: str
    inside_the_home: bool
    shows_storm_damage: bool


class EstimatePart(Answer):
    part: Part
    seen: str
    shown: bool


class LooksWrong(Answer):
    reason: str
    quote: str | None
    status: Literal["established", "unsure", "missing"]


class Findings(Answer):
    dwelling: Dwelling
    other_structures: list[OtherStructure]
    photos: list[Photo]
    estimate_parts: list[EstimatePart]
    nothing_looks_wrong: LooksWrong
