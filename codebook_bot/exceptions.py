class DomainError(Exception):
    """Application-level expected error."""


class NotFoundError(DomainError):
    pass


class PermissionError(DomainError):
    pass


class ValidationError(DomainError):
    pass


class ExternalServiceError(DomainError):
    pass
