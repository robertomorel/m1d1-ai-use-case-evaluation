"""Project-wide thresholds and settings."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KNOWLEDGE_DIR = ROOT / "knowledge"
DATA_DIR = ROOT / "data"
LOG_PATH = ROOT / "logs" / "decisions.jsonl"

CLASSIFIER_MIN_CONF = 0.60
LLM_MIN_CONF = 0.70
MAX_INPUT_CHARS = 2000
RETRIEVE_K = 3

MONTHLY_TICKETS = 25_000

# LLM settings (Claude). Override the model with the SUPPORT_MODEL env var.
DEFAULT_MODEL = "claude-haiku-5-5"
LLM_TIMEOUT_SECONDS = 20.0
LLM_MAX_TOKENS = 1024
# USD per 1M tokens (input, output) — Anthropic first-party prices, cached 2026-11-03.
PRICES_PER_MTOK: dict[str, tuple[float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}

# Classifier layer answers from a template only above this confidence, and only for how-to questions.
CLASSIFIER_TEMPLATE_CONF = 0.90
