class PickleError(Exception):
    def __init__(self, error_message: str) -> None:
        self.error_message = error_message

    def __str__(self) -> str:
        return repr(self.error_message)


class ServerError(Exception):
    def __init__(self, error_message: str) -> None:
        self.error_message = error_message

    def __str__(self) -> str:
        return repr(self.error_message)


class SocketError(Exception):
    def __init__(self, error_message: str) -> None:
        self.error_message = error_message

    def __str__(self) -> str:
        return repr(self.error_message)
