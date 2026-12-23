"""Request identity resolution (NFR-04).

Local and demo scope only: the caller names a known seeded user in the X-User-Id header. Production
authentication (tokens, sessions) is out of scope for Sprint 3.
"""
from domain.errors import NotFoundError, UnauthenticatedError
from domain.models import User
from repositories.reference_repository import UserRepository


class IdentityService:
    def __init__(self, users: UserRepository) -> None:
        self._users = users

    def resolve(self, user_id: str | None) -> User:
        if not user_id:
            raise UnauthenticatedError("X-User-Id header is required")
        try:
            return self._users.get(user_id)
        except NotFoundError as exc:
            raise UnauthenticatedError("unknown user") from exc
