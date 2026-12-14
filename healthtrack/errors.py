"""Domain exception classes for HealthTrack AI."""

from healthtrack import config


class InputError(Exception):
    """Raised when user-submitted symptom input fails validation."""

    def __init__(
        self,
        code: str,
        message: str | None = None,
        status_code: int | None = None,
        selected_ids: list[str] | None = None,
        symptoms_text: str = "",
    ) -> None:
        default_status, default_msg = config.ERROR_TABLE.get(
            code, (422, config.MSG_UNABLE_TO_PREDICT)
        )
        self.code = code
        self.message = message if message is not None else default_msg
        self.status_code = status_code if status_code is not None else default_status
        self.selected_ids = list(selected_ids or [])
        self.symptoms_text = symptoms_text
        super().__init__(self.message)


class PredictionUnavailable(Exception):
    """Raised when the model artifact or inference cannot produce predictions."""

    def __init__(self, message: str | None = None) -> None:
        status, default_msg = config.ERROR_TABLE["PREDICTION_UNAVAILABLE"]
        self.code = "PREDICTION_UNAVAILABLE"
        self.status_code = status
        self.message = message if message is not None else default_msg
        super().__init__(self.message)
