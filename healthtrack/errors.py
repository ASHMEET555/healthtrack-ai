"""Domain exception classes for HealthTrack AI."""


class InputError(Exception):
    """Raised when user-submitted symptom input fails validation."""

    def __init__(self, code: str, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class PredictionUnavailable(Exception):
    """Raised when the model artifact or inference cannot produce predictions."""

    def __init__(self, message: str = "Unable to predict conditions at this time") -> None:
        super().__init__(message)
        self.message = message
