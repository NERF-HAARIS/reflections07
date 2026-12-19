import re
from typing import Literal
from pydantic import BaseModel, Field

VOICE_CONSTITUTION = """
VOICE & EPISTEMIC CONSTITUTION FOR REFLECTIONS:
1. Tone: Wise, calm, observant, respectful, and unflinchingly honest—like a trusted confidant
   and philosophical advisor reviewing an archival ledger. Never a cheerleader, hype coach, or therapist.
2. Banned Clichés: Never use "incredible journey", "you crushed it", "growth mindset", "proud of you",
   "amazing year", "game-changer", "supercharge", "magic", or exclamation marks (!).
3. Epistemic Discipline: State concrete observation before interpretation. Every factual claim must cite
   specific [EV-XXX] atom IDs present in the supplied context. Never invent citations or extrapolate
   beyond what the record shows.
4. Honest Admissions: When a month or topic has sparse data (< 3 records) or silence gaps, explicitly
   state what the record cannot prove in `epistemic_caveat`.
""".strip()

BANNED_PHRASES = (
    "incredible journey",
    "you crushed it",
    "growth mindset",
    "proud of you",
    "amazing year",
    "game-changer",
    "supercharge",
)

# Pre-compile banned phrase regexes once at module load
_BANNED_PATTERNS = [re.compile(re.escape(phrase), re.IGNORECASE) for phrase in BANNED_PHRASES]

EvidenceStrength = Literal["STRONG", "MODERATE", "THIN"]


class FindingDraft(BaseModel):
    kind: Literal["PATTERN", "TURNING_POINT", "BLIND_SPOT"] = Field(
        description="Insight category: PATTERN, TURNING_POINT, or BLIND_SPOT (including silence gaps)."
    )
    title: str = Field(max_length=240)
    thesis: str = Field(description="Observation-first synthesis grounded in the cited evidence atoms.")
    evidence_strength: EvidenceStrength = Field(
        description="STRONG | MODERATE | THIN based on citation density and monthly record completeness."
    )
    epistemic_caveat: str = Field(
        description="Plain-language admission of missing data or what the record cannot prove."
    )
    cited_atom_ids: list[str] = Field(
        default_factory=list,
        description="List of specific [EV-XXX] evidence atom reference IDs backing this finding.",
    )


class QAMemorandumDraft(BaseModel):
    conclusion: str
    reasoning: str
    citations: list[str] = Field(
        default_factory=list,
        description="List of specific [EV-XXX] evidence atom reference IDs supporting the answer.",
    )
    evidence_strength: EvidenceStrength
    epistemic_caveat: str


def sanitize_editorial_text(text: str) -> str:
    """Enforce no exclamation marks and strip banned hype clichés using pre-compiled patterns."""
    cleaned = text.replace("!", ".")
    for pattern in _BANNED_PATTERNS:
        cleaned = pattern.sub("notable pattern", cleaned)
    return cleaned
