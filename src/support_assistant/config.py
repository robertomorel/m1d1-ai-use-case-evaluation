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
