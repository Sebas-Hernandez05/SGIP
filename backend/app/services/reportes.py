"""Service layer for citizen reports, evidences, and manual classification."""

from pathlib import Path
from uuid import UUID, uuid4

from app.core.storage import StorageUnavailable, SupabaseStorageClient
from app.repositories.duplicados import DuplicadosRepository
from app.repositories.reportes import (
    ReportForbidden, ReportNotFound, ReportRuleError, ReportesRepository,
)
from app.schemas.reportes import ClassificationInput, CommentCreate
from app.services.accounts import PermissionDenied
from app.services.sessions import Channel, SessionService


def _valid_image_signature(content: bytes, mime: str) -> bool:
    if mime == "image/jpeg":
        return content.startswith(b"\xff\xd8\xff")
    if mime == "image/png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if mime == "image/webp":
        return len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    return True


class ReportesService:
    def __init__(
        self,
        repository: ReportesRepository,
        storage: SupabaseStorageClient,
        sessions: SessionService,
        token: str,
        channel: Channel,
        verified: bool,
    ):
        self._repository = repository
        self._storage = storage
        self._sessions = sessions
        self._token = token
        self._channel = channel
        self._verified = verified

    def _require_citizen(self, actor: dict):
        if actor["rol"] != "ciudadano":
            raise PermissionDenied

    def _require_staff_web(self, actor: dict):
        if actor["rol"] != "funcionario" or self._channel != "web":
            raise PermissionDenied

    def _require_viewer(self, actor: dict, owner_id: UUID):
        if actor["rol"] == "ciudadano":
            if actor["id"] != owner_id:
                raise ReportForbidden
            return
        if actor["rol"] == "funcionario" and self._channel == "web":
            return
        raise PermissionDenied

    def create_report(
        self,
        ubicacion_texto: str,
        latitud: float | None,
        longitud: float | None,
        descripcion: str,
        photo_bytes: bytes | None,
        photo_name: str | None,
        photo_mime: str | None,
    ) -> dict:
        loc = ubicacion_texto.strip()
        if len(loc) < 3 or len(loc) > 250:
            raise ReportRuleError("La ubicación aproximada debe tener entre 3 y 250 caracteres.")
        desc = descripcion.strip()
        if len(desc) > 2000:
            raise ReportRuleError("La descripción no puede superar 2000 caracteres.")
        if photo_bytes is None and len(desc) < 10:
            raise ReportRuleError("Describe el problema (mínimo 10 caracteres) o adjunta una fotografía.")

        if (latitud is None) != (longitud is None):
            raise ReportRuleError("Latitud y longitud deben enviarse juntas.")
        if latitud is not None and not (-90.0 <= latitud <= 90.0 and -180.0 <= longitud <= 180.0):
            raise ReportRuleError("Coordenadas geográficas fuera de rango.")

        report_id = uuid4()
        uploaded_bucket: str | None = None
        object_path: str | None = None

        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_citizen(actor)
            evidence_data = None
            if photo_bytes is not None:
                if len(photo_bytes) == 0:
                    raise ReportRuleError("El archivo de fotografía está vacío.")
                tipo_id, allowed_mimes, max_bytes = self._repository.active_evidence_policy(cursor)
                mime = (photo_mime or "").strip().lower()
                if mime not in allowed_mimes:
                    raise ReportRuleError("Formato de fotografía no admitido por la parametrización vigente.")
                if not _valid_image_signature(photo_bytes, mime):
                    raise ReportRuleError("El contenido del archivo no corresponde a una imagen válida.")
                if len(photo_bytes) > max_bytes:
                    raise ReportRuleError("La fotografía supera el tamaño máximo permitido.")

                ext = Path(photo_name or "evidencia.jpg").suffix.lower() or ".jpg"
                if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
                    ext = ".png" if mime == "image/png" else ".jpg"
                object_path = f"reportes/{report_id}/{uuid4().hex}{ext}"
                uploaded_bucket = self._storage.upload_object(object_path, photo_bytes, mime)
                evidence_data = {
                    "tipo_evidencia_id": tipo_id,
                    "bucket": uploaded_bucket,
                    "object_path": object_path,
                    "nombre_archivo": Path(photo_name or f"foto{ext}").name[:120],
                    "mime_type": mime,
                    "tamano_bytes": len(photo_bytes),
                }

            try:
                return self._repository.create_report(
                    cursor, actor["id"], report_id, loc, latitud, longitud, desc, evidence_data
                )
            except Exception:
                if uploaded_bucket and object_path:
                    self._storage.delete_object(uploaded_bucket, object_path)
                raise

    def list_mine(self) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_citizen(actor)
            return {"items": self._repository.list_mine(cursor, actor["id"])}

    def list_all(self, estado: str | None = None, only_pending: bool = False) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_staff_web(actor)
            return {"items": self._repository.list_all(cursor, estado, only_pending)}

    def list_catalogs(self) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_staff_web(actor)
            return self._repository.list_catalogs_for_staff(cursor)

    def get_detail(self, report_id: UUID) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            detail = self._repository.get_detail(cursor, report_id)
            self._require_viewer(actor, detail["ciudadano_id"])
            return detail

    def add_comment(self, report_id: UUID, payload: CommentCreate) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            summary = self._repository.get_summary(cursor, report_id)
            self._require_viewer(actor, summary["ciudadano_id"])
            return self._repository.add_comment(cursor, report_id, actor["id"], payload.contenido)

    def classify(self, report_id: UUID, payload: ClassificationInput) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_staff_web(actor)
            duplicates = DuplicadosRepository()
            duplicates.lock_report_owner(cursor, report_id)
            report = self._repository.classify(
                cursor, report_id, actor["id"], payload.categoria_id,
                payload.prioridad_id, payload.zona_id, payload.estado_codigo, payload.nota,
            )
            duplicates.reconcile_report(cursor, report_id)
            return report

    def download_evidence(self, report_id: UUID, evidence_id: UUID) -> tuple[bytes, str, str]:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            summary = self._repository.get_summary(cursor, report_id)
            self._require_viewer(actor, summary["ciudadano_id"])
            ev = self._repository.get_evidence(cursor, report_id, evidence_id)
        data = self._storage.download_object(ev["bucket"], ev["object_path"])
        return data, ev["mime_type"], ev["nombre_archivo"]
