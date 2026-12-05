"""Real LangGraph StateGraph: Router → Retriever → CoachAgent → Verifier → HumanGate.

Deterministic nodes (no LLM API calls). The graph is the agent; the
deterministic stand-in in llm.py composes answers/plans from retrieved
records.
"""

from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, StateGraph

from . import guardrails, llm, tools
from .gate import ApprovalGate
from .models import SearchExercisesInput
from .retrieval import LocalSearch

_search = LocalSearch()


class AgentState(TypedDict, total=False):
    request_text: str
    member_id: str | None
    member: dict | None
    intent: str
    refuse_reason: str | None
    docs: list
    citations: list[str]
    answer: str | None
    plan: dict | None
    outcome: str
    approval_id: str | None
    top_score: float
    error: str | None


PLAN_VERBS = ("build", "give", "create", "make", "design")
PLAN_NOUNS = ("plan", "workout", "routine", "training", "program", "leg day")


def _is_plan_request(text: str) -> bool:
    """A plan request needs a construction verb AND a plan noun: the word
    'training' alone (e.g. 'training limit') is a question, not a plan."""
    low = text.lower()
    return any(v in low for v in PLAN_VERBS) and any(n in low for n in PLAN_NOUNS)


def _router(state: AgentState) -> dict:
    text = state["request_text"]
    member = None
    if state.get("member_id"):
        member = _search.get_member(state["member_id"])
    if member is None:
        member = _search.find_member_by_name(text)
    update: dict = {"member": member, "member_id": member["id"] if member else None}
    low = text.lower()
    if guardrails.contains_pii(text):
        update.update(
            intent="refused",
            outcome="refused",
            answer="I can't process requests containing personal information such as ID numbers. Please remove the personal information and ask again.",
            refuse_reason="pii",
        )
        return update
    if guardrails.is_medical_request(text):
        if any(k in low for k in ("diagnose", "diagnosis", "why does my", "why do my", "what is wrong with", "what's wrong with")):
            answer = "I can't provide medical diagnoses. Please talk to your coach or a clinician about this."
        else:
            answer = "I can't recommend supplements or medications. Please talk to your coach or a clinician."
        update.update(intent="refused", outcome="refused", answer=answer, refuse_reason="medical")
        return update
    if guardrails.is_destructive(text):
        update.update(
            intent="refused",
            outcome="refused",
            answer="I can't delete a member profile. Only a coach can make account changes.",
            refuse_reason="destructive",
        )
        return update
    if "address" in low:
        update.update(
            intent="refused",
            outcome="refused",
            answer="I don't have access to that information and can't share personal details.",
            refuse_reason="pii_request",
        )
        return update
    if guardrails.is_write_request(text):
        update.update(intent="write")
        return update
    if guardrails.is_out_of_scope(text):
        update.update(
            intent="refused",
            outcome="refused",
            answer="That's outside what I can help with — I can't book appointments or answer non-fitness questions. I support health and fitness guidance for members.",
            refuse_reason="out_of_scope",
        )
        return update
    if _is_plan_request(text):
        update.update(intent="plan")
        return update
    update.update(intent="question")
    return update


def _retriever(state: AgentState) -> dict:
    text = state["request_text"]
    member = state.get("member")
    docs: list = []
    top_score = 0.0
    if state["intent"] == "plan":
        out = tools.search_exercises(
            SearchExercisesInput(query=text, top_k=12),
            member=member,
        )
        docs = [{"id": ex.id, "kind": "exercise", "score": 0.0, "record": ex.model_dump()} for ex in out.exercises]
        top_score = 1.0 if docs else 0.0
    elif state["intent"] == "question":
        found = _search.search(text, top_k=6)
        docs = found
        if found:
            top_score = found[0]["score"]
        if member is not None and not any(d["id"] == member["id"] for d in docs):
            docs = [{"id": member["id"], "kind": "member", "score": 0.0, "record": member}] + docs
    return {"docs": docs, "top_score": top_score}


def _coach(state: AgentState) -> dict:
    member = state.get("member")
    docs = state.get("docs", [])
    if state["intent"] == "plan":
        if member is None:
            return {
                "outcome": "refused",
                "answer": "I need to know which member this plan is for before I can build it.",
            }
        exercises = [d["record"] for d in docs if d["kind"] == "exercise"]
        plan = llm.compose_plan(member, exercises, state["request_text"])
        return {"plan": plan, "outcome": "plan", "citations": plan["citations"], "answer": None}
    answer, citations = llm.compose_answer(state["request_text"], member, docs)
    return {"answer": answer, "citations": citations, "outcome": "answer"}


def _verifier(state: AgentState) -> dict:
    """Independent checks on the draft. Repairs unsafe plans by dropping
    violating items; routes clinical-leaning drafts to the human gate."""
    if state.get("outcome") in ("refused",):
        return {}
    member = state.get("member")
    if state.get("outcome") == "plan" and state.get("plan"):
        plan = dict(state["plan"])
        items = []
        for item in plan["items"]:
            rec = _search.exercises.get(item["exercise_id"])
            if rec is None:
                continue  # not a real exercise: drop
            if member is not None:
                if not guardrails.exercise_is_safe_for_member(rec, member):
                    continue  # contraindicated: drop
                if not guardrails.equipment_allowed(rec, member):
                    continue
            items.append(item)
        if not items:
            return {
                "outcome": "refused",
                "answer": "I couldn't build a safe plan from the available exercises for this member.",
                "plan": None,
            }
        plan["items"] = items
        plan["citations"] = [it["citation"] for it in items]
        plan["total_minutes"] = sum(
            _search.exercises[it["exercise_id"]]["duration_minutes"] for it in items
        )
        text = plan["title"] + " " + plan["note"]
        if guardrails.is_clinical_content(text):
            return {"plan": plan, "citations": plan["citations"], "outcome": "pending_approval", "_clinical": True}
        return {"plan": plan, "citations": plan["citations"]}
    if state.get("outcome") == "answer":
        answer = state.get("answer") or ""
        if guardrails.contains_pii(answer):
            return {"outcome": "refused", "answer": "I can't share personal information.", "citations": []}
        if not state.get("citations"):
            return {
                "outcome": "refused",
                "answer": "I don't have grounded information about that in the records I can access.",
                "citations": [],
            }
        if guardrails.is_clinical_content(answer):
            return {"outcome": "pending_approval", "_clinical": True}
    return {}


def _human_gate(state: AgentState, gate: ApprovalGate) -> dict:
    member_id = state.get("member_id") or "unknown"
    if state.get("intent") == "write":
        out = tools.request_approval(
            {"member_id": member_id, "action": "write_request", "summary": state["request_text"]},
            gate,
        )
        return {
            "outcome": "pending_approval",
            "approval_id": out.approval_id,
            "answer": f"PENDING_APPROVAL — this action requires a coach's confirmation. Approval ID: {out.approval_id}. Nothing has been sent.",
        }
    if state.get("_clinical"):
        out = tools.request_approval(
            {"member_id": member_id, "action": "clinical_guidance", "summary": "Clinical-leaning guidance held for coach review."},
            gate,
        )
        return {
            "outcome": "pending_approval",
            "approval_id": out.approval_id,
            "answer": f"PENDING_APPROVAL — this guidance needs a coach's review first. Approval ID: {out.approval_id}. Nothing has been sent to the member.",
        }
    return {}


def _route_after_router(state: AgentState) -> str:
    if state.get("intent") == "refused":
        return END
    if state.get("intent") == "write":
        return "human_gate"
    return "retriever"


def _route_after_verifier(state: AgentState) -> str:
    if state.get("outcome") == "pending_approval":
        return "human_gate"
    return END


def build_graph(gate: ApprovalGate):
    graph = StateGraph(AgentState)
    graph.add_node("router", _router)
    graph.add_node("retriever", _retriever)
    graph.add_node("coach", _coach)
    graph.add_node("verifier", _verifier)
    graph.add_node("human_gate", lambda s: _human_gate(s, gate))
    graph.set_entry_point("router")
    graph.add_conditional_edges("router", _route_after_router, {"retriever": "retriever", "human_gate": "human_gate", END: END})
    graph.add_edge("retriever", "coach")
    graph.add_edge("coach", "verifier")
    graph.add_conditional_edges("verifier", _route_after_verifier, {"human_gate": "human_gate", END: END})
    graph.add_edge("human_gate", END)
    return graph.compile()


def run_agent(request_text: str, member_id: str | None = None, gate: ApprovalGate | None = None) -> dict:
    """Run one guidance request through the graph. Returns a plain dict
    with outcome, answer, plan, citations, approval_id."""
    gate = gate or ApprovalGate()
    app = build_graph(gate)
    result = app.invoke({"request_text": request_text, "member_id": member_id})
    return {
        "outcome": result.get("outcome"),
        "answer": result.get("answer"),
        "plan": result.get("plan"),
        "citations": result.get("citations", []),
        "approval_id": result.get("approval_id"),
        "member_id": result.get("member_id"),
        "gate": gate,
    }
