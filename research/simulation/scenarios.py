"""What can happen at the records desk, and how often we assume it does.

The shares are our own choices, not measurements. Attacks are far more common here than
in real life, so that there are enough of them to learn from and to count.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Scenario:
    name: str
    genuine: bool  # is the person at the desk the student?
    share: float
    description: str


SCENARIOS = (
    Scenario("normal", True, 0.78, "The student replies in time"),
    Scenario("slow_reply", True, 0.04, "The first request runs out; the student answers the next"),
    Scenario("no_reply", True, 0.02, "The student's phone cannot reply"),
    Scenario("expired_credential", True, 0.02, "The student's credential is too old"),
    Scenario("outdated_reference", True, 0.01, "The reference was corrected after issue"),
    Scenario("copied_credential", False, 0.03, "A copied credential, shown from another wallet"),
    Scenario("replayed_reply", False, 0.01, "An old reply is sent to a new request"),
    Scenario("forged_credential", False, 0.01, "The text of a credential was changed"),
    Scenario("revoked_credential", False, 0.01, "A stolen wallet that was reported"),
    Scenario("borrowed_wallet", False, 0.04, "The student's unlocked wallet, held by someone else"),
    Scenario("relayed_request", False, 0.03, "The student is tricked into approving from elsewhere"),
)
BY_NAME = {scenario.name: scenario for scenario in SCENARIOS}
