class DomainError(Exception):
    """Base class for domain rule violations."""


class InvalidRequestError(DomainError):
    """Input failed structural validation at order intake (AC-01)."""


class InvalidOrderStateException(DomainError):
    """Requested order transition or operation is not allowed in the current state."""


class InsufficientStockError(DomainError):
    """Reservation would drive on-hand inventory below zero."""


class NotFoundError(DomainError):
    """Referenced entity does not exist."""


class PartialPickException(DomainError):
    """Collected items do not cover the order lines; the order remains CONFIRMED (AC-06)."""


class PermissionDeniedError(DomainError):
    """Actor lacks the role or warehouse assignment required for the action (NFR-04)."""


class UnauthenticatedError(DomainError):
    """Request has no identity, or the identity is unknown (HTTP 401)."""
