"""Permission checks and human review of duplicate candidates."""

from contextlib import contextmanager
from uuid import UUID

from app.repositories.duplicados import DuplicateConflict, DuplicadosRepository
from app.repositories.reportes import ReportesRepository
from app.schemas.duplicados import DuplicateReviewInput, DuplicateState
from app.services.accounts import PermissionDenied
from app.services.sessions import Channel, SessionService


class DuplicadosService:
    def __init__(
        self,
        repository: DuplicadosRepository,
        reports: ReportesRepository,
        sessions: SessionService,
        token: str,
        channel: Channel,
        verified: bool,
    ):
        self._repository = repository
        self._reports = reports
        self._sessions = sessions
        self._token = token
        self._channel = channel
        self._verified = verified

    @contextmanager
    def _authorized(self):
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            if actor["rol"] != "funcionario" or self._channel != "web":
                raise PermissionDenied
            yield cursor, actor["id"]

    def list_candidates(self, estado: DuplicateState, limite: int, desplazamiento: int) -> dict:
        with self._authorized() as (cursor, _):
            return self._repository.list_candidates(cursor, estado, limite, desplazamiento)

    def get_detail(self, candidate_id: UUID) -> dict:
        with self._authorized() as (cursor, _):
            return self._repository.get_detail(cursor, candidate_id)

    def review(self, candidate_id: UUID, payload: DuplicateReviewInput) -> dict:
        with self._authorized() as (cursor, actor_id):
            candidate = self._repository.lock_candidate(cursor, candidate_id)
            if candidate["estado_revision"] != "pendiente":
                if (
                    candidate["estado_revision"] == payload.decision
                    and candidate["revisado_por_id"] == actor_id
                    and candidate["observacion_revision"] == payload.justificacion
                ):
                    return self._repository.get_detail(cursor, candidate_id)
                raise DuplicateConflict
            if not candidate["vigente"] or not candidate["coincide"]:
                raise DuplicateConflict

            self._repository.record_review(cursor, candidate_id, actor_id, payload.decision, payload.justificacion)
            self._reports.add_duplicate_history(
                cursor, candidate["reporte_id"], candidate["reporte_original_id"], actor_id,
                candidate_id, payload.decision, payload.justificacion,
            )
            return self._repository.get_detail(cursor, candidate_id)
