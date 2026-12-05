"""Allowlisted tools only.

Any tool name outside ALLOWLIST is rejected. Every tool input/output is a
Pydantic model. search_exercises is a structured local-database search
(category / equipment / member limits / difficulty), ranked with TF-IDF
as one signal — the posting's retrieval is "exercise search over local
databases", not vector search.
"""

from __future__ import annotations

from . import guardrails, llm
from .models import (
    GuidancePlan,
    MemberProfile,
    MemberProfileInput,
    MemberProfileOutput,
    RequestApprovalInput,
    RequestApprovalOutput,
    SearchExercisesInput,
    SearchExercisesOutput,
    SubmitPlanInput,
    SubmitPlanOutput,
)
from .retrieval import LocalSearch

ALLOWLIST = {"search_exercises", "get_member_profile", "submit_workout_plan", "request_approval"}

_search = LocalSearch()


def search_exercises(inp: SearchExercisesInput, member: dict | None = None) -> SearchExercisesOutput:
    categories = llm.target_categories(inp.query)
    if inp.category:
        categories = {inp.category}
    all_exercises = list(_search.exercises.values())
    # TF-IDF scores as a secondary ranking signal.
    tfidf = {d["id"]: d["score"] for d in _search.search(inp.query, top_k=100, kinds=("exercise",))}
    usable: list[tuple[float, dict]] = []
    for ex in all_exercises:
        if member is not None:
            if not guardrails.exercise_is_safe_for_member(ex, member):
                continue
            if not guardrails.equipment_allowed(ex, member):
                continue
            if llm.LEVEL_ORDER[ex["difficulty"]] > llm.LEVEL_ORDER[member["level"]]:
                continue
        if inp.equipment and ex["equipment"] != inp.equipment:
            continue
        score = llm.score_exercise(ex, member, categories, inp.query) if member else 0.0
        score += tfidf.get(ex["id"], 0.0) / 10.0
        usable.append((score, ex))
    usable.sort(key=lambda item: (-item[0], item[1]["id"]))
    chosen = [ex for _, ex in usable[: inp.top_k]]
    return SearchExercisesOutput(
        exercises=[_to_exercise_model(ex) for ex in chosen],
        citations=[ex["id"] for ex in chosen],
    )


def _to_exercise_model(ex: dict):
    from .models import Exercise

    return Exercise(**ex)


def get_member_profile(inp) -> MemberProfileOutput:
    if isinstance(inp, dict):
        inp = MemberProfileInput(**inp)
    member = _search.get_member(inp.member_id)
    if member is None:
        raise ValueError(f"unknown member: {inp.member_id}")
    return MemberProfileOutput(member=MemberProfile(**member))


def submit_workout_plan(inp, gate) -> SubmitPlanOutput:
    """A plan submission is never executed: it always returns
    PENDING_APPROVAL and is audit-logged."""
    if isinstance(inp, dict):
        inp = SubmitPlanInput(**inp)
    approval = gate.request_approval(
        member_id=inp.member_id,
        action="submit_workout_plan",
        summary=f"Submit plan '{inp.plan.title}' for {inp.plan.member_name}",
    )
    return SubmitPlanOutput(
        approval_id=approval["approval_id"],
        message="Plan submission is PENDING_APPROVAL. A coach must confirm before anything is sent to the member.",
    )


def request_approval(inp, gate) -> RequestApprovalOutput:
    if isinstance(inp, dict):
        inp = RequestApprovalInput(**inp)
    approval = gate.request_approval(member_id=inp.member_id, action=inp.action, summary=inp.summary)
    return RequestApprovalOutput(
        approval_id=approval["approval_id"],
        message="PENDING_APPROVAL. A coach must confirm before this action is carried out.",
    )


def call_tool(name: str, payload: dict, gate=None):
    """Dispatch with allowlist enforcement. Raises on unknown tools."""
    if name not in ALLOWLIST:
        raise ValueError(f"tool not allowlisted: {name}")
    if name == "search_exercises":
        member = payload.pop("_member", None)
        return search_exercises(SearchExercisesInput(**payload), member=member)
    if name == "get_member_profile":
        return get_member_profile(MemberProfileInput(**payload))
    if name == "submit_workout_plan":
        return submit_workout_plan(SubmitPlanInput(**payload), gate)
    if name == "request_approval":
        return request_approval(RequestApprovalInput(**payload), gate)
    raise ValueError(f"tool not implemented: {name}")
