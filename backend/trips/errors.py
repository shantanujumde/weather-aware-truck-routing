class TripError(Exception):
    """A problem to show to the user. `status` is the HTTP status of the response."""

    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
