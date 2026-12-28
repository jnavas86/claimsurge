"""The days left to pay or deny a claim: 60 days from when the insurer received notice of it, Florida Statutes
627.70131(7)(a) (https://m.flsenate.gov/statutes/627.70131). Days are Florida's calendar days.

Not modeled, and the screen says so: the extension of up to 30 days that regulators can order in a declared emergency
and the excuse for a policyholder's fraud or lack of cooperation (subsection 5), and the pauses during mediation or
other dispute resolution and while a policyholder is late with requested information (subsection 8).
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

DAYS_TO_DECIDE = 60
FLORIDA = ZoneInfo("America/New_York")


def day(moment: datetime | str) -> date:
    """The day in Florida at a moment, a time with its offset from UTC."""
    if isinstance(moment, str):
        moment = datetime.fromisoformat(moment)
    return moment.astimezone(FLORIDA).date()


def notice_day(record: dict) -> date:
    """When the insurer was told of a claim in the claims system: the day it holds, or else the day it was filed."""
    given = record.get("notice_received")
    return date.fromisoformat(given) if given else day(record["filed_at"])


def days_left(record: dict, now: datetime) -> int:
    """Below zero once the 60 days are past."""
    return (notice_day(record) + timedelta(days=DAYS_TO_DECIDE) - day(now)).days


def made_up_notice(sample: dict, filed: datetime, landfall: str) -> str | None:
    """The notice day made up for a simulated claim, counted back from when it's filed and never before the storm, or
    None for a sample claim without one."""
    ago = sample.get("made_up_notice_days_ago")
    if ago is None:
        return None
    return max(day(filed) - timedelta(days=ago), day(landfall)).isoformat()
