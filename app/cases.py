"""Opens a case in the working store for every home in the storm's path. It only reads the claims system."""

from datetime import datetime, timezone

from app import policyholder, sample_data, storm
from app.connector import ClaimsSystem, imagery
from app.store.working_store import WorkingStore

# Where case numbers start for homes that aren't sample claims, which keep their own numbers.
FIRST_NUMBER = 1001
# Fields of a policy record that a case doesn't copy: the case measures its own distance to the storm.
NOT_COPIED = ("id", "km_from_storm_center")


def homes_in_path(claims: ClaimsSystem, path: dict) -> list[dict]:
    return [policy for policy in claims.policies() if storm.in_path(policy, path)]


def open_cases(claims: ClaimsSystem, store: WorkingStore) -> int:
    """Opens the cases that are missing and returns how many. Cases that exist are left as they are."""
    path = storm.load()
    homes = homes_in_path(claims, path)
    numbers = case_numbers(homes)
    opened = {case["policy_id"] for case in store.cases()}
    opened_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return sum(
        store.add_case(new_case(home, numbers[home["policy_id"]], path, opened_at))
        for home in homes
        if home["policy_id"] not in opened
    )


def case_numbers(homes: list[dict]) -> dict[str, str]:
    """A case number for each home: a sample claim's own number, or the next new one in policy order."""
    samples = sample_data.claim_numbers()
    others = sorted(home["policy_id"] for home in homes if home["policy_id"] not in samples)
    return {**samples, **{policy_id: f"CS-2026-{n:05d}" for n, policy_id in enumerate(others, FIRST_NUMBER)}}


def new_case(policy: dict, case_id: str, path: dict, opened_at: str) -> dict:
    """A case ready to store, with the first message to its policyholder."""
    case = {
        "case_id": case_id,
        "policy_id": policy["policy_id"],
        "storm": path["name"],
        "opened_at": opened_at,
        "km_from_storm_center": storm.km_from_center(policy["lat"], policy["lon"], path),
        "policy": {key: value for key, value in policy.items() if key not in NOT_COPIED},
        "pictures": imagery.pictures(policy["policy_id"]),
    }
    return {**case, **policyholder.first_contact(case, path, opened_at)}
