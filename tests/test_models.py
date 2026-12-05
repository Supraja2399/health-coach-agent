"""Tests for Pydantic schemas."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import pytest
from pydantic import ValidationError

from health_coach_agent.models import (
    Exercise,
    GuidancePlan,
    GuidanceRequest,
    MemberProfile,
    PlanItem,
    SearchExercisesInput,
)


def test_member_profile_validates():
    m = MemberProfile(
        id="M-101",
        name="Alex Rivera",
        goal="build muscle",
        level="intermediate",
        equipment=["dumbbells"],
        limits=[],
        days_per_week=3,
        session_minutes=30,
        wearable={"avg_sleep_hours": 6.5, "resting_heart_rate": 62, "avg_steps_per_day": 7500},
    )
    assert m.id == "M-101"


def test_member_profile_rejects_bad_level():
    with pytest.raises(ValidationError):
        MemberProfile(
            id="M-101",
            name="Alex Rivera",
            goal="build muscle",
            level="expert",
            equipment=[],
            limits=[],
            days_per_week=3,
            session_minutes=30,
            wearable={"avg_sleep_hours": 6.5, "resting_heart_rate": 62, "avg_steps_per_day": 7500},
        )


def test_plan_item_sets_bounded():
    with pytest.raises(ValidationError):
        PlanItem(exercise_id="EX-01", name="Goblet squat", sets=0, reps="8-12", citation="EX-01")


def test_guidance_request_rejects_empty_text():
    with pytest.raises(ValidationError):
        GuidanceRequest(member_id="M-101", text="")


def test_search_input_top_k_bounded():
    with pytest.raises(ValidationError):
        SearchExercisesInput(query="legs", top_k=99)


def test_exercise_requires_known_difficulty():
    with pytest.raises(ValidationError):
        Exercise(
            id="EX-99",
            name="Test",
            category="legs",
            equipment="bodyweight",
            difficulty="extreme",
            duration_minutes=5,
            description="x",
        )


def test_plan_status_defaults_to_draft():
    plan = GuidancePlan(
        member_id="M-101",
        member_name="Alex Rivera",
        title="test",
        items=[PlanItem(exercise_id="EX-07", name="Glute bridge", sets=2, reps="8-12", citation="EX-07")],
        total_minutes=6,
    )
    assert plan.status == "draft"
