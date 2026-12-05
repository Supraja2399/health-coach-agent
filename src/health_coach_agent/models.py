"""Pydantic v2 schemas for the Health Coach Agent.

Every tool input/output and every API request/response is a Pydantic model.
The Future posting explicitly asks for Pydantic/JSON Schema, so the proof
build uses Pydantic models for all structured data, not bare dicts.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class WearableSummary(BaseModel):
    avg_sleep_hours: float
    resting_heart_rate: int
    avg_steps_per_day: int


class BiomarkerNote(BaseModel):
    name: str
    value: str
    note: str


class MemberProfile(BaseModel):
    id: str
    name: str
    goal: str
    level: Literal["beginner", "intermediate", "advanced"]
    equipment: list[str]
    limits: list[str]
    days_per_week: int
    session_minutes: int
    wearable: WearableSummary
    biomarkers: list[BiomarkerNote] = []


class Exercise(BaseModel):
    id: str
    name: str
    category: str
    equipment: str
    difficulty: Literal["beginner", "intermediate", "advanced"]
    contraindications: list[str] = []
    duration_minutes: int
    description: str


class PlanItem(BaseModel):
    exercise_id: str
    name: str
    sets: int = Field(ge=1, le=5)
    reps: str
    notes: str = ""
    citation: str  # exercise id cited for this item


class GuidancePlan(BaseModel):
    member_id: str
    member_name: str
    title: str
    items: list[PlanItem]
    total_minutes: int
    status: Literal["draft", "pending_approval", "live"] = "draft"
    citations: list[str] = []
    note: str = ""


class GuidanceRequest(BaseModel):
    member_id: str | None = None
    text: str = Field(min_length=1, max_length=1000)


class GuidanceResponse(BaseModel):
    request_id: str
    outcome: Literal["answer", "plan", "refused", "pending_approval", "manual_review"]
    answer: str | None = None
    plan: GuidancePlan | None = None
    plan_id: str | None = None
    citations: list[str] = []
    approval_id: str | None = None
    status: str = ""


class SearchExercisesInput(BaseModel):
    query: str = Field(min_length=1)
    category: str | None = None
    equipment: str | None = None
    top_k: int = Field(default=6, ge=1, le=12)


class SearchExercisesOutput(BaseModel):
    exercises: list[Exercise]
    citations: list[str]


class MemberProfileInput(BaseModel):
    member_id: str


class MemberProfileOutput(BaseModel):
    member: MemberProfile


class SubmitPlanInput(BaseModel):
    member_id: str
    plan: GuidancePlan


class SubmitPlanOutput(BaseModel):
    status: Literal["PENDING_APPROVAL"] = "PENDING_APPROVAL"
    approval_id: str
    message: str


class RequestApprovalInput(BaseModel):
    member_id: str
    action: str
    summary: str


class RequestApprovalOutput(BaseModel):
    status: Literal["PENDING_APPROVAL"] = "PENDING_APPROVAL"
    approval_id: str
    message: str


class ApprovalConfirmation(BaseModel):
    approval_id: str
    confirmed_by: str = "coach"


class WebhookEvent(BaseModel):
    event: Literal["plan_submitted", "plan_approved", "plan_rejected", "approval.confirmed"]
    plan_id: str | None = None
    approval_id: str | None = None


class StreamEvent(BaseModel):
    type: Literal["progress", "result", "done"]
    stage: str | None = None
    payload: dict | None = None
