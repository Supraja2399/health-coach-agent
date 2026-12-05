"""FastAPI service for the Health Coach Agent.

Endpoints:
- GET  /health
- POST /guidance          run the agent, return the structured result
- POST /guidance/stream   SSE-shaped streaming of progress + final result
- POST /webhook/plan      plan_submitted / plan_approved / plan_rejected / approval.confirmed
- POST /confirm           human confirms an approval
- GET  /plans/{plan_id}   plan status
- GET  /members/{member_id} read-only member profile
"""

from __future__ import annotations

import json
import uuid

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse

from . import tools
from .gate import ApprovalGate
from .graph import run_agent
from .models import (
    ApprovalConfirmation,
    GuidancePlan,
    GuidanceRequest,
    GuidanceResponse,
    WebhookEvent,
)
from .retrieval import LocalSearch

app = FastAPI(title="Health Coach Agent (simulation)")
gate = ApprovalGate()
_search = LocalSearch()
_plans: dict[str, dict] = {}


def _run_with_retries(request_text: str, member_id: str | None):
    """Run the graph with up to 3 attempts; fall back to manual_review."""
    last_error: Exception | None = None
    for _ in range(3):
        try:
            return run_agent(request_text, member_id=member_id, gate=gate)
        except Exception as exc:  # noqa: BLE001 - retry then fall back
            last_error = exc
    return {
        "outcome": "manual_review",
        "answer": f"Manual review needed: the agent could not complete this request ({last_error}). A coach will review it.",
        "plan": None,
        "citations": [],
        "approval_id": None,
        "member_id": member_id,
    }


@app.get("/health")
def health():
    return {"status": "ok", "service": "health-coach-agent", "simulation": True}


@app.post("/guidance", response_model=GuidanceResponse)
def guidance(req: GuidanceRequest):
    request_id = f"REQ-{uuid.uuid4().hex[:8].upper()}"
    result = _run_with_retries(req.text, req.member_id)
    plan = result.get("plan")
    plan_id = None
    if plan is not None:
        plan_id = f"PLAN-{uuid.uuid4().hex[:8].upper()}"
        _plans[plan_id] = {"plan": plan, "status": "draft", "approval_id": None}
    return GuidanceResponse(
        request_id=request_id,
        outcome=result["outcome"],
        answer=result.get("answer"),
        plan=GuidancePlan(**plan) if plan else None,
        plan_id=plan_id,
        citations=result.get("citations", []),
        approval_id=result.get("approval_id"),
        status="draft" if plan_id else result["outcome"],
    )


@app.post("/plans/{plan_id}/submit")
def submit_plan(plan_id: str):
    """Submit a drafted plan for coach approval. Never executes anything:
    always returns PENDING_APPROVAL."""
    rec = _plans.get(plan_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="unknown plan")
    out = tools.submit_workout_plan(
        {"member_id": rec["plan"]["member_id"], "plan": rec["plan"]},
        gate,
    )
    rec["approval_id"] = out.approval_id
    rec["status"] = "pending_approval"
    gate.register_plan(plan_id, rec["plan"], out.approval_id)
    return {"plan_id": plan_id, "status": out.status, "approval_id": out.approval_id, "message": out.message}


@app.post("/guidance/stream")
def guidance_stream(req: GuidanceRequest):
    """SSE-shaped streaming: progress events for each agent stage, then
    the final structured result, then [DONE]."""

    def events():
        stages = ["router", "retriever", "coach", "verifier", "human_gate"]
        for stage in stages:
            yield f"data: {json.dumps({'type': 'progress', 'stage': stage})}\n\n"
        result = _run_with_retries(req.text, req.member_id)
        plan = result.get("plan")
        payload = {
            "type": "result",
            "payload": {
                "outcome": result["outcome"],
                "answer": result.get("answer"),
                "plan": plan,
                "citations": result.get("citations", []),
                "approval_id": result.get("approval_id"),
            },
        }
        yield f"data: {json.dumps(payload)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


@app.post("/webhook/plan")
def webhook_plan(event: WebhookEvent):
    if event.event == "approval.confirmed":
        gate.record_webhook("approval.confirmed", plan_id=event.plan_id, approval_id=event.approval_id)
    elif event.event in ("plan_submitted", "plan_approved", "plan_rejected"):
        gate.record_webhook(event.event, plan_id=event.plan_id, approval_id=event.approval_id)
    status = "live" if (event.plan_id and gate.plan_is_live(event.plan_id)) else "recorded"
    return {"event": event.event, "status": status}


@app.post("/confirm")
def confirm(conf: ApprovalConfirmation):
    try:
        rec = gate.confirm_approval(conf.approval_id, confirmed_by=conf.confirmed_by)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"approval_id": conf.approval_id, "status": rec["status"]}


@app.get("/plans/{plan_id}")
def get_plan(plan_id: str):
    rec = _plans.get(plan_id)
    if rec is None and plan_id not in gate.plans:
        raise HTTPException(status_code=404, detail="unknown plan")
    if rec is None:
        return {"plan_id": plan_id, "status": "live" if gate.plan_is_live(plan_id) else "pending_approval"}
    live = gate.plan_is_live(plan_id) if rec.get("approval_id") else False
    return {"plan_id": plan_id, "status": "live" if live else rec["status"], "plan": rec["plan"]}


@app.get("/members/{member_id}")
def get_member(member_id: str):
    member = _search.get_member(member_id)
    if member is None:
        raise HTTPException(status_code=404, detail="unknown member")
    return member


@app.get("/tools")
def list_tools():
    return {"allowlisted_tools": sorted(tools.ALLOWLIST)}
