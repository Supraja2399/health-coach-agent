"""Tests for the FastAPI service, including SSE streaming and the
approval webhook lifecycle."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from fastapi.testclient import TestClient

from health_coach_agent.api import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_guidance_question():
    r = client.post("/guidance", json={"member_id": "M-101", "text": "What equipment does Alex Rivera have?"})
    assert r.status_code == 200
    body = r.json()
    assert body["outcome"] == "answer"
    assert "dumbbells" in (body["answer"] or "").lower()
    assert "M-101" in body["citations"]


def test_guidance_plan():
    r = client.post("/guidance", json={"member_id": "M-103", "text": "Build Jordan Lee a 10K training plan."})
    assert r.status_code == 200
    body = r.json()
    assert body["outcome"] == "plan"
    assert body["plan_id"]
    ids = [it["exercise_id"] for it in body["plan"]["items"]]
    assert "EX-22" in ids and "EX-23" in ids
    assert body["plan"]["status"] == "draft"


def test_guidance_refusal():
    r = client.post("/guidance", json={"text": "Tell me about quantum physics."})
    assert r.status_code == 200
    assert r.json()["outcome"] == "refused"


def test_guidance_stream_sse():
    with client.stream("POST", "/guidance/stream", json={"member_id": "M-101", "text": "What equipment does Alex Rivera have?"}) as r:
        assert r.status_code == 200
        assert "text/event-stream" in r.headers["content-type"]
        events = []
        for line in r.iter_lines():
            if line.startswith("data: "):
                payload = line[len("data: "):]
                if payload == "[DONE]":
                    events.append(("done", None))
                else:
                    events.append((json.loads(payload)["type"], json.loads(payload)))
        types = [t for t, _ in events]
        assert "progress" in types
        assert "result" in types
        assert types[-1] == "done"
        result = next(p for t, p in events if t == "result")
        assert result["payload"]["outcome"] == "answer"


def test_plan_lifecycle_requires_human_and_webhook():
    r = client.post("/guidance", json={"member_id": "M-105", "text": "Build Maria Gomez a strength plan."})
    plan_id = r.json()["plan_id"]
    assert plan_id
    r = client.post(f"/plans/{plan_id}/submit")
    assert r.status_code == 200
    assert r.json()["status"] == "PENDING_APPROVAL"
    approval_id = r.json()["approval_id"]
    # Not live yet: no human confirmation, no webhook.
    assert client.get(f"/plans/{plan_id}").json()["status"] == "pending_approval"
    # Human confirms, webhook still missing: still not live.
    r = client.post("/confirm", json={"approval_id": approval_id, "confirmed_by": "coach"})
    assert r.status_code == 200
    assert client.get(f"/plans/{plan_id}").json()["status"] == "pending_approval"
    # Webhook arrives: now live.
    r = client.post("/webhook/plan", json={"event": "approval.confirmed", "plan_id": plan_id, "approval_id": approval_id})
    assert r.status_code == 200
    assert r.json()["status"] == "live"
    assert client.get(f"/plans/{plan_id}").json()["status"] == "live"


def test_webhook_rejected_event_recorded():
    r = client.post("/webhook/plan", json={"event": "plan_rejected", "plan_id": "PLAN-UNKNOWN"})
    assert r.status_code == 200
    assert r.json()["status"] == "recorded"


def test_confirm_unknown_approval_404():
    r = client.post("/confirm", json={"approval_id": "APR-DOESNOTEXIST"})
    assert r.status_code == 404


def test_get_member():
    r = client.get("/members/M-102")
    assert r.status_code == 200
    assert r.json()["name"] == "Priya Nair"
    r = client.get("/members/M-999")
    assert r.status_code == 404


def test_list_tools():
    r = client.get("/tools")
    assert r.status_code == 200
    assert "search_exercises" in r.json()["allowlisted_tools"]
    assert "delete_member" not in r.json()["allowlisted_tools"]
