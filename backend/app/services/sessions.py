"""Session admission, authorization and token handling."""

from collections.abc import Callable
from datetime import timezone
import hashlib
import secrets

from app.core.security import verify_password
from app.repositories.sessions import IDLE_LIFETIME, SessionRejected, SessionsRepository
from app.schemas.sessions import Channel, SessionPublic, SessionUser

RESTRICTED_CHANNELS = {"funcionario": "web", "administrador": "web", "cuadrilla": "movil"}


class ChannelDenied(Exception):
    """The independently verified channel is required or does not match."""


def _authorize_channel(role: str, channel: Channel, verified: bool) -> None:
    if role == "ciudadano":
        return
    if not verified or RESTRICTED_CHANNELS.get(role) != channel:
        raise ChannelDenied


def _public_session(account: dict, session: dict) -> SessionPublic:
    return SessionPublic(
        usuario=SessionUser(id=account["id"], nombre=account["nombre"], correo=account["correo"], rol=account["rol"]),
        expira_en=session["expira_en"].astimezone(timezone.utc),
        inactiva_en=min(session["expira_en"], session["ultima_actividad_en"] + IDLE_LIFETIME).astimezone(timezone.utc),
    )


def _token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode("ascii")).digest()


def _authorize_session(channel: Channel, verified: bool) -> Callable[[str, str], None]:
    def authorize(role: str, session_channel: str) -> None:
        if session_channel != channel:
            raise ChannelDenied
        _authorize_channel(role, channel, verified)

    return authorize


class SessionService:
    def __init__(self, repository: SessionsRepository):
        self.repository = repository

    def login(
        self, email: str, password: str, channel: Channel, verified: bool, *, device_id=None
    ) -> tuple[SessionPublic, str]:
        account = self.repository.find_account(email)
        valid_password = verify_password(password, account["password_hash"] if account else None)
        if not valid_password or account is None or account["estado"] != "activo":
            raise SessionRejected
        _authorize_channel(account["rol"], channel, verified)

        token = secrets.token_urlsafe(32)
        owner, session = self.repository.replace_session(account, channel, _token_hash(token), device_id=device_id)
        return _public_session(owner, session), token

    def current(
        self, token: str, channel: Channel, verified: bool, *, revoke: bool = False, device_id=None
    ) -> SessionPublic:
        owner, session = self.repository.use_session(
            _token_hash(token),
            _authorize_session(channel, verified),
            revoke=revoke,
            expected_device_id=device_id,
        )
        return _public_session(owner, session)

    def authorized_transaction(self, token: str, channel: Channel, verified: bool, *, device_id=None):
        return self.repository.session_transaction(
            _token_hash(token), _authorize_session(channel, verified), expected_device_id=device_id
        )
