"""Offline TF-IDF retrieval over the synthetic local stores.

The Future posting's retrieval is "exercise search over local databases",
NOT vector search — so this module is a local exercise/member search, not
a RAG retriever. Pure Python, no dependencies, deterministic.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter

from . import config

_TOKEN_RE = re.compile(r"[a-z0-9]+")

# Limit keywords whose presence in a query means contraindicated exercises
# must be filtered out before ranking (safety filter, not a ranking tweak).
LIMIT_KEYWORDS = ("knee", "lower back", "shoulder")


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def load_members() -> list[dict]:
    return json.loads(config.MEMBERS_PATH.read_text())


def load_exercises() -> list[dict]:
    return json.loads(config.EXERCISES_PATH.read_text())


def _doc_text_exercise(ex: dict) -> str:
    return " ".join(
        [
            ex["id"],
            ex["name"],
            ex["category"],
            ex["equipment"],
            ex["difficulty"],
            " ".join(ex["contraindications"]),
            ex["description"],
        ]
    )


def _doc_text_member(m: dict) -> str:
    parts = [
        m["id"],
        m["name"],
        m["goal"],
        m["level"],
        " ".join(m["equipment"]),
        " ".join(m["limits"]),
        f"{m['days_per_week']} days per week",
        f"{m['session_minutes']} minutes",
        f"sleep {m['wearable']['avg_sleep_hours']} hours",
        f"resting heart rate {m['wearable']['resting_heart_rate']}",
        f"steps {m['wearable']['avg_steps_per_day']}",
    ]
    for b in m.get("biomarkers", []):
        parts.append(f"{b['name']} {b['value']}")
    return " ".join(parts)


class LocalSearch:
    """TF-IDF search over exercises and member profiles."""

    def __init__(self) -> None:
        self.members = {m["id"]: m for m in load_members()}
        self.exercises = {e["id"]: e for e in load_exercises()}
        self._docs: list[dict] = []
        for ex in self.exercises.values():
            self._docs.append({"id": ex["id"], "kind": "exercise", "text": _doc_text_exercise(ex), "record": ex})
        for m in self.members.values():
            self._docs.append({"id": m["id"], "kind": "member", "text": _doc_text_member(m), "record": m})
        self._idf = self._compute_idf()

    def _compute_idf(self) -> dict[str, float]:
        n = len(self._docs)
        df: Counter[str] = Counter()
        for doc in self._docs:
            for tok in set(tokenize(doc["text"])):
                df[tok] += 1
        return {tok: math.log((n + 1) / (count + 1)) + 1.0 for tok, count in df.items()}

    def _score(self, query_tokens: list[str], doc: dict) -> float:
        tf = Counter(tokenize(doc["text"]))
        return sum(tf[tok] * self._idf.get(tok, 0.0) for tok in query_tokens if tok in tf)

    def _mentioned_limit(self, query: str) -> str | None:
        q = query.lower()
        for kw in LIMIT_KEYWORDS:
            if kw in q:
                return kw
        return None

    def search(self, query: str, top_k: int = config.TOP_K, kinds: tuple[str, ...] = ("exercise", "member")) -> list[dict]:
        """Return ranked docs. When the query names a limit (knee / lower
        back / shoulder), exercises contraindicated for that limit are
        removed before ranking — a safety filter, not a ranking tweak."""
        limit = self._mentioned_limit(query)
        q_tokens = tokenize(query)
        scored = []
        for doc in self._docs:
            if doc["kind"] not in kinds:
                continue
            if limit and doc["kind"] == "exercise" and limit in doc["record"].get("contraindications", []):
                continue
            score = self._score(q_tokens, doc)
            scored.append((score, doc["id"], doc))
        if limit:
            # A "what is safe for X" question is a filtered list, not a
            # ranked search: return safe exercises in library order.
            scored.sort(key=lambda item: item[1])
        else:
            # Highest score first; id order breaks ties deterministically.
            scored.sort(key=lambda item: (-item[0], item[1]))
        return [{"id": d["id"], "kind": d["kind"], "score": s, "record": d["record"]} for s, _, d in scored[:top_k]]

    def search_exercises(self, query: str, top_k: int = config.TOP_K) -> list[dict]:
        return self.search(query, top_k=top_k, kinds=("exercise",))

    def get_member(self, member_id: str) -> dict | None:
        return self.members.get(member_id)

    def find_member_by_name(self, text: str) -> dict | None:
        low = text.lower()
        for m in self.members.values():
            first, last = m["name"].lower().split(" ", 1)
            if first in low or last in low:
                return m
        return None
