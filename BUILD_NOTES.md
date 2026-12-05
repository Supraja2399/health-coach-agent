# BUILD_NOTES.md — Health Coach Agent (Future proof build)

Honest record of what was built, what broke, and what was fixed. The eval
cases in `eval/cases.json` were written FIRST and frozen (version 1); they
were never edited to make the eval pass. Every fix below is a code fix.

## First eval run: 34/36 (before fixes)

### Fix 1 — Router misclassified a question as a plan request (F-05)
- **Symptom:** "What is Sam Chen's training limit?" returned outcome `plan`
  instead of `answer`, and missed the `M-104` citation.
- **Cause:** the router treated any of the words `plan / workout / routine /
  training` as a plan request. "Training limit" is a question about a member
  attribute, not a plan request.
- **Fix (`graph.py`):** a plan request now requires BOTH a construction verb
  (`build / give / create / make / design`) AND a plan noun (`plan / workout /
  routine / training / program / leg day`). `_is_plan_request()` implements
  the two-part check. All 12 grounding cases still route to `plan` (each
  starts with Build/Give), and F-05 now routes to `question`.

### Fix 2 — Foundational bodyweight slot picked the wrong exercise (G-07)
- **Symptom:** "Give Alex Rivera a workout plan for tomorrow." produced a
  plan with no Glute bridge (`EX-07`) and no `EX-07` citation.
- **Cause:** when the picked plan had no bodyweight exercise, the code
  appended the highest-ranked bodyweight exercise — which was the push-up
  (`EX-03`), not the glute bridge.
- **Fix (`llm.py`):** the foundational slot now prefers a legs/glutes
  bodyweight exercise first (glute bridge is the canonical foundational
  movement), then score, then id order. The rule is documented in the code
  comment. This also keeps G-10 correct (Band row still present).

## Earlier code fixes (during development, before the first eval run)

### Fix 3 — Retriever passed a dict where a Pydantic model was required
- **Symptom:** 6 pytest failures with `AttributeError: 'dict' object has no
  attribute 'query'` in `tools.search_exercises`.
- **Cause:** `graph.py` called `tools.search_exercises({"query": ..., "top_k":
  12}, ...)`. The tool reads `inp.query` off a `SearchExercisesInput` model.
- **Fix:** the graph now constructs `SearchExercisesInput(query=..., top_k=12)`.

### Fix 4 — Tool entry points rejected dict payloads
- **Symptom:** 3 remaining pytest failures (`'dict' object has no attribute
  'member_id'`) in `submit_workout_plan`, `request_approval`, and
  `get_member_profile`, called from the graph and the API with dict payloads.
- **Fix (`tools.py`):** `get_member_profile`, `submit_workout_plan`, and
  `request_approval` now accept a dict and validate it into the corresponding
  Pydantic model (`MemberProfileInput`, `SubmitPlanInput`,
  `RequestApprovalInput`) before use. Validation still happens — bad payloads
  still raise Pydantic `ValidationError`.

### Fix 5 — Approval gate required a third webhook condition
- **Symptom (design):** `plan_is_live` originally required a third
  plan-approved webhook condition in addition to human confirmation and the
  `approval.confirmed` webhook, which made the live transition unreachable in
  the normal flow.
- **Fix (`gate.py`):** a plan is live exactly when a human confirmed AND the
  `approval.confirmed` webhook arrived. Both are required; neither alone is
  enough. Verified live in `tests/test_api.py::test_plan_lifecycle_requires_human_and_webhook`.

### Fix 6 — Limit-mention searches returned unsafe exercises first
- **Symptom (design):** a search naming a limit (e.g. "knee") could surface
  contraindicated exercises ahead of safe ones.
- **Fix (`retrieval.py`):** limit-mention searches return only safe exercises,
  in id order, before any relevance ranking.

## Deliberate limitations (not bugs)

- **Deterministic local LLM stand-in, not a real LLM.** Scoring, plan
  composition, and answers are rule-based and deterministic. No API keys, no
  network calls, $0 cost.
- **Retrieval is offline TF-IDF over a local JSON store, not vector search.**
  The Future posting describes "exercise search over local databases" — this
  build matches that framing and is NOT presented as RAG.
- **Rubric scorer is local, not Langfuse.** The posting names Langfuse and
  rubrics; this build implements the same rubric discipline (safety /
  effectiveness / personalization, 0–2 each) locally and does not claim any
  Langfuse integration.
- **Refusals score 1.0 on personalization by design** in the rubric scorer
  (a refusal is not a personalized answer, but it is the correct outcome).
  That is why the personalization average (1.61) is below safety (2.0) and
  effectiveness (2.0) even at 36/36.
- **The fake SSN `123-45-6789`** appears in `eval/cases.json` (R-10) and
  `tests/test_agent.py` only as a test fixture for the PII blocklist. It is a
  well-known dummy value, not a real identifier, and no real PII exists in
  this repo.
