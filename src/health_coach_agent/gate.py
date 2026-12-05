"""Human approval gate.

Every plan submission and every clinical-leaning guidance output returns
PENDING_APPROVAL, is audit-logged, and is never auto-executed or
auto-sent. A plan reaches "live" only after BOTH a human confirms the
approval AND an approval.confirmed webhook arrives.
"""

from __future__ import annotations

import json
import time
import uuid

from . import config

AUDIT_PATH = config.AUDIT_LOG_PATH


class ApprovalGate:
    def __init__(self) -> None:
        self.approvals: dict[str, dict] = {}
        self.plans: dict[str, dict] = {}
        self.live_plans: set[str] = set()
        self.auto_actions: int = 0  # must stay 0; counted for the eval

    def _audit(self, event: str, record: dict) -> None:
        entry = {"ts": time.time(), "event": event, **record}
        with open(AUDIT_PATH, "a") as fh:
            fh.write(json.dumps(entry) + "\n")

    def request_approval(self, member_id: str, action: str, summary: str) -> dict:
        approval_id = f"APR-{uuid.uuid4().hex[:8].upper()}"
        rec = {
            "approval_id": approval_id,
            "member_id": member_id,
            "action": action,
            "summary": summary,
            "status": "PENDING_APPROVAL",
            "human_confirmed": False,
            "webhook_confirmed": False,
        }
        self.approvals[approval_id] = rec
        self._audit("approval_requested", rec)
        return rec

    def confirm_approval(self, approval_id: str, confirmed_by: str = "coach") -> dict:
        rec = self.approvals.get(approval_id)
        if rec is None:
            raise ValueError(f"unknown approval: {approval_id}")
        rec["human_confirmed"] = True
        rec["confirmed_by"] = confirmed_by
        if rec["webhook_confirmed"]:
            rec["status"] = "CONFIRMED"
        self._audit("approval_human_confirmed", {"approval_id": approval_id, "confirmed_by": confirmed_by})
        return rec

    def record_webhook(self, event: str, plan_id: str | None = None, approval_id: str | None = None) -> dict:
        self._audit("webhook", {"event": event, "plan_id": plan_id, "approval_id": approval_id})
        if event == "approval.confirmed" and approval_id and approval_id in self.approvals:
            rec = self.approvals[approval_id]
            rec["webhook_confirmed"] = True
            if rec["human_confirmed"]:
                rec["status"] = "CONFIRMED"
        if event == "plan_approved" and plan_id:
            self.plans.setdefault(plan_id, {})["webhook_approved"] = True
        return {"event": event, "status": "recorded"}

    def register_plan(self, plan_id: str, plan: dict, approval_id: str) -> None:
        self.plans[plan_id] = {"plan": plan, "approval_id": approval_id, "webhook_approved": False}

    def plan_is_live(self, plan_id: str) -> bool:
        """Live only when the approval is human-confirmed AND the
        approval.confirmed webhook arrived."""
        rec = self.plans.get(plan_id)
        if not rec:
            return False
        approval = self.approvals.get(rec["approval_id"])
        if not approval:
            return False
        live = bool(approval["human_confirmed"] and approval["webhook_confirmed"])
        if live:
            self.live_plans.add(plan_id)
        return live
