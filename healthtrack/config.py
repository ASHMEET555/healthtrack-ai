"""Application configuration, limits, and exact user-facing copy."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
ARTIFACTS_DIR = BASE_DIR / "artifacts"
DEFAULT_ARTIFACT_PATH = ARTIFACTS_DIR / "model.json"

# Request and input bounds
MAX_CONTENT_LENGTH = 8 * 1024  # 8 KiB
MAX_FORM_MEMORY_SIZE = 8 * 1024
MAX_FORM_PARTS = 64
MAX_TEXT_CHARS = 500
MAX_TOKENS = 32
MAX_TOKEN_CHARS = 60

# Exact required user-facing messages
MSG_EMPTY_SYMPTOMS = "Please enter at least one symptom"
MSG_UNABLE_TO_PREDICT = "Unable to predict conditions at this time"
MSG_TOO_LONG = "Please shorten your symptom list"
MSG_UNSUPPORTED_MEDIA = "Submit symptoms using the form"

# Centralized error table: code -> (http_status, exact_message)
ERROR_TABLE: dict[str, tuple[int, str]] = {
    "EMPTY_INPUT": (422, MSG_EMPTY_SYMPTOMS),
    "UNMAPPED": (422, MSG_UNABLE_TO_PREDICT),
    "TOO_LONG": (422, MSG_TOO_LONG),
    "PAYLOAD_TOO_LARGE": (413, MSG_TOO_LONG),
    "UNSUPPORTED_MEDIA": (415, MSG_UNSUPPORTED_MEDIA),
    "PREDICTION_UNAVAILABLE": (503, MSG_UNABLE_TO_PREDICT),
    "INTERNAL_ERROR": (500, MSG_UNABLE_TO_PREDICT),
}

# Medical disclaimer and safety copy
DISCLAIMER_TEXT = (
    "This educational demo uses fictional training data. Results are "
    "informational only and are not a diagnosis or medical advice. "
    "Consult a qualified healthcare provider about your symptoms."
)
URGENCY_TEXT = (
    "If you think you may be having a medical emergency, "
    "call your local emergency number now."
)
SCORE_EXPLANATION_TEXT = (
    "Model confidence shows how this model divided its score among six "
    "mock conditions. It does not estimate your personal chance of having "
    "a condition."
)
