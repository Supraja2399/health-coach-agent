"""Shared configuration for the Health Coach Agent proof build."""

import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
DATA_DIR = ROOT / "data" / "synthetic"
MEMBERS_PATH = DATA_DIR / "members.json"
EXERCISES_PATH = DATA_DIR / "exercises.json"

# Audit log lives outside the repo dir (same pattern as the Bask/Telnyx builds).
AUDIT_LOG_PATH = pathlib.Path("/tmp/health-coach-audit.jsonl")

# Retrieval / confidence thresholds.
TOP_K = 6
MIN_SHARED_TOKENS = 2  # token-overlap floor for a "grounded" answer
