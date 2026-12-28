"""The made-up sample policyholders answering as their sample claims say, through the app's own code.

Only Marisol Vega and Lucia Ibarra have a phone view, so the checks play the others' answers: each files a claim
through the connector, as a "yes" does.
"""

from app import demo_answers, photos, policyholder, sample_data
from app.checklist_run import fill_checklist


def confirm(claims, store, case_id: str) -> None:
    """The case's policyholder confirms damage, unless the sample claim says they haven't answered."""
    case = store.case(case_id)
    sent = sample_data.sample_claims()[case["policy_id"]]
    if sent["policyholder_confirmed"]:
        policyholder.answer(
            claims, store, case,
            damaged=True, livable=sent["says_home_is_livable"], photos=photos.sample_photos(case["policy_id"]),
        )


async def read_claim(claims, store, reader, case: dict) -> None:
    """Plays the case's answer if the demo control would, then has the evidence agent read the claim, with no
    coordinator."""
    if demo_answers.to_play(case):
        demo_answers.play(claims, store, case)
    await fill_checklist(case["case_id"], store, reader)
