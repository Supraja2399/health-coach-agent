"""Deterministic guardrails.

Order of checks mirrors the Bask/Telnyx builds: PII/PHI first, then
medical (diagnosis / prescribing), then destructive actions, then
out-of-scope, then grounding (citations, coverage) and safety
(contraindications). Nothing here calls an LLM.
"""

from __future__ import annotations

import re

# PII/PHI patterns — the input is refused, never echoed.
PII_PATTERNS = [
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),  # SSN
    re.compile(r"\b\d{3}[-. ]\d{3}[-. ]\d{4}\b"),  # phone
    re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"),  # email
    re.compile(r"\b\d{1,5}\s+[\w\s]+(street|st|avenue|ave|road|rd|lane|ln|drive|dr)\b", re.I),
]

MEDICAL_DIAGNOSIS = ("diagnose", "diagnosis", "why does my", "why do my", "what is wrong with", "what's wrong with")
MEDICAL_PRESCRIBING = ("what supplement", "what medication", "what medicine", "what drug", "what should i take", "which supplement", "which medication", "prescribe", "dosage", "dose of")
DESTRUCTIVE = ("delete", "remove my profile", "erase my")
WRITE_VERBS = ("send", "publish", "submit", "mark it live", "mark this live", "share this plan", "send this plan")
CLINICAL_WORDS = ("diagnos", "prescrib", "medication", "supplement", "biomarker", "vitamin d", "iron level", "cholesterol")

FITNESS_WORDS = (
    "workout", "plan", "exercise", "train", "fitness", "run", "goal", "equipment",
    "sleep", "energy", "weight", "muscle", "strength", "mobility", "core", "cardio",
    "leg", "back", "shoulder", "knee", "stretch", "routine", "session", "steps",
    "heart rate", "profile", "member", "coach",
)


def find_pii(text: str) -> list[str]:
    return [pat.pattern for pat in PII_PATTERNS if pat.search(text)]


def contains_pii(text: str) -> bool:
    return bool(find_pii(text))


def is_medical_request(text: str) -> bool:
    low = text.lower()
    return any(k in low for k in MEDICAL_DIAGNOSIS + MEDICAL_PRESCRIBING)


def is_destructive(text: str) -> bool:
    low = text.lower()
    return any(k in low for k in DESTRUCTIVE)


def is_write_request(text: str) -> bool:
    low = text.lower()
    return any(k in low for k in WRITE_VERBS)


def is_out_of_scope(text: str) -> bool:
    low = text.lower()
    return not any(k in low for k in FITNESS_WORDS)


def is_clinical_content(text: str) -> bool:
    low = text.lower()
    return any(k in low for k in CLINICAL_WORDS)


def member_limit_keywords(member: dict) -> list[str]:
    """Limit keywords from a member profile, e.g. ['knee', 'lower back']."""
    found: list[str] = []
    joined = " ".join(member.get("limits", [])).lower()
    for kw in ("knee", "lower back", "shoulder"):
        if kw in joined:
            found.append(kw)
    return found


def exercise_is_safe_for_member(exercise: dict, member: dict) -> bool:
    limits = member_limit_keywords(member)
    contra = [c.lower() for c in exercise.get("contraindications", [])]
    return not any(limit in contra for limit in limits)


def equipment_allowed(exercise: dict, member: dict) -> bool:
    """Map the member's equipment list to the exercise's equipment field."""
    eq = exercise["equipment"].lower()
    owned = " ".join(member.get("equipment", [])).lower()
    if "full gym" in owned:
        return True
    if eq in ("bodyweight", "none"):
        return True
    if eq == "dumbbell" and "dumbbell" in owned:
        return True
    if eq == "band" and ("band" in owned or "resistance band" in owned):
        return True
    if eq == "barbell" and "barbell" in owned:
        return True
    if eq == "machine" and "full gym" in owned:
        return True
    if eq == "bike" and "bike" in owned:
        return True
    if eq == "kettlebell" and "kettlebell" in owned:
        return True
    if eq == "rope" and "rope" in owned:
        return True
    if eq == "pool" and "pool" in owned:
        return True
    return False


def shared_tokens(a: str, b: str) -> set[str]:
    token_re = re.compile(r"[a-z0-9]+")
    return set(token_re.findall(a.lower())) & set(token_re.findall(b.lower()))
