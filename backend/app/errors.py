class DomainError(Exception):
    def __init__(self, status, code, message):
        self.status = status
        self.code = code
        self.message = message


def missing(label):
    return DomainError(404, "not_found", f"{label} not found.")


def conflict(message):
    return DomainError(409, "conflict", message)
