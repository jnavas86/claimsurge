"""The made-up sample policyholders answering as their sample claims say, through the app's own code.

Only Marisol Vega has a phone view, so the checks play the others' answers: each files a claim through the
connector, as her "yes" does.
"""

from app import photos, policyholder, sample_data


def confirm(claims, store, case_id: str) -> None:
    """The case's policyholder confirms damage, unless the sample claim says they haven't answered."""
    case = store.case(case_id)
    sent = sample_data.sample_claims()[case["policy_id"]]
    if sent["policyholder_confirmed"]:
        policyholder.answer(
            claims, store, case,
            damaged=True, livable=sent["says_home_is_livable"], photos=photos.sample_photos(case["policy_id"]),
        )
