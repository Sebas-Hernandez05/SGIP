"""Inbox operations authorized by the central session."""

from uuid import UUID

from app.repositories.notificaciones import NotificacionesRepository
from app.schemas.sessions import Channel
from app.services.sessions import SessionService


class NotificacionesService:
    def __init__(
        self, repository: NotificacionesRepository, sessions: SessionService,
        token: str, channel: Channel, verified: bool,
    ) -> None:
        self._repository = repository
        self._sessions = sessions
        self._token = token
        self._channel = channel
        self._verified = verified

    def list_inbox(self, solo_no_leidas: bool, limite: int, offset: int) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            return self._repository.list_inbox(cursor, actor["id"], solo_no_leidas, limite, offset)

    def mark_as_read(self, notificacion_id: UUID) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            return self._repository.mark_as_read(cursor, actor["id"], notificacion_id)
