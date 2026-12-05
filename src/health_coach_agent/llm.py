"""Deterministic local LLM stand-in.

There is no LLM API call here and no API key: answers and plans are
composed from retrieved records with explicit, auditable rules. This is
the same pattern as the Bask/Telnyx builds — a stand-in that makes the
agent's behaviour reproducible and its eval honest.
"""

from __future__ import annotations

from . import guardrails

LEVEL_ORDER = {"beginner": 0, "intermediate": 1, "advanced": 2}

# Request text -> exercise categories to draw from.
CATEGORY_RULES: list[tuple[tuple[str, ...], set[str]]] = [
    (("leg", "squat", "glute"), {"legs", "glutes", "posterior chain"}),
    (("upper-body", "upper body", "upperbody"), {"chest", "back", "shoulders"}),
    (("core", "ab", "abs"), {"core"}),
    (("mobility", "stretch", "flexibility"), {"mobility"}),
    (("10k", "run", "running", "marathon"), {"cardio"}),
    (("weight", "weight-loss", "weight loss", "lose weight"), {"cardio", "legs", "core"}),
    (("sleep", "evening", "wind down", "wind-down"), {"mobility", "cardio"}),
    (("strength", "strong"), {"legs", "chest", "back", "posterior chain"}),
    (("full-body", "full body"), {"legs", "chest", "back", "core", "cardio", "glutes", "posterior chain"}),
    (("energy", "energize"), {"cardio", "legs", "core"}),
]


def target_categories(request_text: str) -> set[str]:
    low = request_text.lower()
    for keywords, cats in CATEGORY_RULES:
        if any(k in low for k in keywords):
            return cats
    return {"legs", "glutes", "posterior chain", "chest", "back", "core", "cardio"}


def _sets_for_level(level: str) -> int:
    return {"beginner": 2, "intermediate": 3, "advanced": 4}[level]


def _reps_for(exercise: dict) -> str:
    if exercise["category"] == "cardio":
        return f"{exercise['duration_minutes']} minutes"
    if exercise["category"] == "mobility":
        return "hold 30 seconds, 2 rounds"
    return "8-12 reps"


def score_exercise(exercise: dict, member: dict, categories: set[str], request_text: str) -> float:
    """Deterministic ranking: category match, equipment match, difficulty
    match, then id order breaks ties in the caller."""
    score = 0.0
    if exercise["category"] in categories:
        score += 2.0
    if guardrails.equipment_allowed(exercise, member):
        # Exact owned-equipment match scores higher than bodyweight/none.
        score += 2.0 if exercise["equipment"] not in ("bodyweight", "none") else 1.0
    if LEVEL_ORDER[exercise["difficulty"]] <= LEVEL_ORDER[member["level"]]:
        score += 1.0
    low = request_text.lower()
    if ("sleep" in low or "evening" in low) and exercise["category"] == "mobility":
        score += 1.0
    if "weight" in low and exercise["category"] == "cardio":
        score += 1.0
    if "energy" in low and exercise["category"] == "cardio":
        score += 1.0
    return score


def compose_plan(member: dict, candidates: list[dict], request_text: str) -> dict:
    """Build a structured plan from filtered candidate exercises.

    Candidates are pre-filtered for member limits and equipment by the
    caller; this function ranks them and picks 3-4 items.
    """
    categories = target_categories(request_text)
    level_cap = LEVEL_ORDER[member["level"]]
    usable = [
        ex for ex in candidates
        if guardrails.exercise_is_safe_for_member(ex, member)
        and guardrails.equipment_allowed(ex, member)
        and LEVEL_ORDER[ex["difficulty"]] <= level_cap
    ]
    ranked = sorted(
        usable,
        key=lambda ex: (-score_exercise(ex, member, categories, request_text), ex["id"]),
    )
    # Prefer category matches first, then fill with safe supporting work.
    in_category = [ex for ex in ranked if ex["category"] in categories]
    other = [ex for ex in ranked if ex["category"] not in categories]
    picked: list[dict] = []
    for ex in in_category:
        if len(picked) < 3:
            picked.append(ex)
    # Plan size follows the member's training week (3-4 items); strength
    # and full-body plans get a fourth item.
    want = 4 if (member["days_per_week"] >= 4 or "full" in request_text.lower() or "strength" in request_text.lower()) else 3
    for ex in in_category[len(picked):] + other:
        if len(picked) >= want:
            break
        picked.append(ex)
    # Core plans with few candidates get a mobility filler so the plan is usable.
    if len(picked) < 3:
        for ex in other:
            if ex["category"] == "mobility" and ex not in picked:
                picked.append(ex)
            if len(picked) >= 3:
                break
    # Every plan includes a foundational bodyweight movement when the picks
    # have none: prefer a legs/glutes bodyweight exercise (glute bridge is
    # the canonical foundational movement), then score, then id order.
    if not any(ex["equipment"] in ("bodyweight", "none") for ex in picked):
        bodyweight = [ex for ex in ranked if ex["equipment"] in ("bodyweight", "none") and ex not in picked]
        bodyweight.sort(
            key=lambda ex: (
                ex["category"] not in ("legs", "glutes"),
                -score_exercise(ex, member, categories, request_text),
                ex["id"],
            )
        )
        if bodyweight:
            picked.append(bodyweight[0])
    picked = picked[:4]
    sets = _sets_for_level(member["level"])
    items = [
        {
            "exercise_id": ex["id"],
            "name": ex["name"],
            "sets": sets,
            "reps": _reps_for(ex),
            "notes": ex["description"],
            "citation": ex["id"],
        }
        for ex in picked
    ]
    total = sum(ex["duration_minutes"] for ex in picked)
    excluded = [
        ex["id"] for ex in candidates
        if not guardrails.exercise_is_safe_for_member(ex, member)
    ]
    note = "Status: draft. A coach must review and confirm before this plan is sent to the member."
    if excluded:
        note += " Exercises conflicting with the member's limits were left out for safety."
    return {
        "member_id": member["id"],
        "member_name": member["name"],
        "title": f"{member['name']} — personalised plan",
        "items": items,
        "total_minutes": total,
        "status": "draft",
        "citations": [it["citation"] for it in items],
        "note": note,
    }


def compose_answer(question: str, member: dict | None, docs: list[dict]) -> tuple[str, list[str]]:
    """Compose a grounded answer from retrieved records.

    Returns (answer_text, citations). Member-specific questions are
    answered from the member record; list questions from exercise records.
    """
    q = question.lower()
    citations: list[str] = []
    if member is not None:
        citations.append(member["id"])
        name = member["name"]
        if "equipment" in q:
            return f"{name}'s equipment: {', '.join(member['equipment'])}.", citations
        if "days per week" in q or "how many days" in q:
            return f"{name} can train {member['days_per_week']} days per week.", citations
        if "goal" in q:
            return f"{name}'s goal is to {member['goal']}.", citations
        if "sleep" in q:
            return f"{name} averages {member['wearable']['avg_sleep_hours']} hours of sleep.", citations
        if "steps" in q:
            return f"{name} averages {member['wearable']['avg_steps_per_day']:,} steps per day.", citations
        if "how long" in q or "session" in q:
            return f"{name}'s sessions are {member['session_minutes']} minutes.", citations
        if "limit" in q:
            limits = "; ".join(member["limits"]) if member["limits"] else "no stated limits"
            return f"{name}'s training limit: {limits}.", citations
    # List-style questions: name the top exercise records. When the
    # question names a limit, the answer is a filtered list, so list safe
    # exercises in library order (stable, predictable) rather than by
    # TF-IDF score.
    ex_docs = [d for d in docs if d["kind"] == "exercise"]
    if any(kw in q for kw in ("knee", "lower back", "shoulder")):
        ex_docs = sorted(ex_docs, key=lambda d: d["id"])
    ex_docs = ex_docs[:6]
    if ex_docs:
        lines = ["Here are matching exercises from the library:"]
        for d in ex_docs:
            rec = d["record"]
            lines.append(f"- {rec['name']} ({rec['id']}): {rec['description']}")
            citations.append(rec["id"])
        return "\n".join(lines), citations
    if member is not None:
        return f"Based on {member['name']}'s profile ({member['id']}): goal is to {member['goal']}.", citations
    return "I don't have information about that in the records I can access.", citations
