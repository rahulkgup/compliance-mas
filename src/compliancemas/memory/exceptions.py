class DuplicateRecordError(Exception):
    """Raised when attempting to store a record with an already-existing record_id."""

    def __init__(self, record_id: str) -> None:
        self.record_id = record_id
        super().__init__(f"Record with id {record_id!r} already exists.")


class RecordNotFoundError(Exception):
    """Raised when a required record cannot be found (e.g., share source missing)."""

    def __init__(self, record_id: str) -> None:
        self.record_id = record_id
        super().__init__(f"Record with id {record_id!r} was not found.")
