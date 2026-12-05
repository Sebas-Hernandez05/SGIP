"""Business logic for work orders and compatible squad assignment (RF-037..RF-041, RF-046, RR-06, RR-07)."""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

from app.core.storage import SupabaseStorageClient
from app.repositories.ordenes import OrdenesRepository, OrderConflict, OrderForbidden, OrderRuleError
from app.repositories.reportes import ReportesRepository
from app.schemas.ordenes import (
    ActivityFinishInput, ActivityPauseInput, OrderAssignInput, OrderCreateInput,
)
from app.services.accounts import PermissionDenied
from app.services.reportes import _valid_image_signature
from app.services.sessions import SessionService


class OrdenesService:
    def __init__(
        self,
        repository: OrdenesRepository,
        sessions: SessionService,
        token: str | None,
        channel: str,
        verified: bool,
        storage: SupabaseStorageClient | None = None,
        reportes_repo: ReportesRepository | None = None,
    ) -> None:
        self._repository = repository
        self._sessions = sessions
        self._token = token
        self._channel = channel
        self._verified = verified
        self._storage = storage or SupabaseStorageClient()
        self._reportes_repo = reportes_repo or ReportesRepository()

    def _require_staff_web(self, actor: dict) -> None:
        if actor["rol"] not in {"funcionario", "administrador"} or self._channel != "web":
            raise PermissionDenied

    def _require_squad_mobile(self, actor: dict) -> None:
        if actor["rol"] != "cuadrilla" or self._channel != "movil":
            raise PermissionDenied

    def list_catalogs(self) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_staff_web(actor)
            return self._repository.list_catalogs(cursor)

    def list_orders(self, reporte_id: UUID | None = None, estado: str | None = None) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_staff_web(actor)
            return {"items": self._repository.list_orders(cursor, reporte_id, estado)}

    def create_order(self, payload: OrderCreateInput) -> dict:
        target_dt = payload.fecha_objetivo
        if target_dt.tzinfo is None:
            target_dt = target_dt.replace(tzinfo=timezone.utc)
        now_utc = datetime.now(timezone.utc)
        if target_dt < now_utc - timedelta(minutes=5):
            raise OrderRuleError("La fecha objetivo de atención no puede estar en el pasado.")

        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_staff_web(actor)
            report = self._repository.get_report_for_order(cursor, payload.reporte_id)
            if report["estado_codigo"] in {"resuelto", "cerrado"}:
                raise OrderConflict("No se puede crear una orden para un reporte resuelto o cerrado.")
            if report["prioridad_id"] is None:
                raise OrderRuleError(
                    "El reporte asociado debe tener una prioridad asignada antes de crear la orden de trabajo."
                )

            if payload.area_responsable_id is not None:
                self._repository.validate_area(cursor, payload.area_responsable_id)
            self._repository.validate_capacities(cursor, payload.capacidad_ids)

            orden_id = self._repository.create_order(
                cursor,
                actor_id=actor["id"],
                reporte_id=payload.reporte_id,
                prioridad_id=report["prioridad_id"],
                area_responsable_id=payload.area_responsable_id,
                fecha_objetivo=target_dt,
                recursos_requeridos=payload.recursos_requeridos,
                capacity_ids=payload.capacidad_ids,
                actividades=[a.model_dump() for a in payload.actividades],
                observacion=payload.observacion,
                reporte_estado=report["estado_codigo"],
            )

            if payload.cuadrilla_id is not None:
                orden = self._repository.lock_order(cursor, orden_id)
                self._repository.assign_squad(
                    cursor,
                    orden=orden,
                    cuadrilla_id=payload.cuadrilla_id,
                    area_responsable_id=payload.area_responsable_id,
                    actor_id=actor["id"],
                    observacion=payload.observacion,
                )

            return self._repository.get_order_detail(cursor, orden_id)

    def get_order_detail(self, orden_id: UUID) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_staff_web(actor)
            return self._repository.get_order_detail(cursor, orden_id)

    def compatible_squads(self, orden_id: UUID, area_responsable_id: UUID | None = None) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_staff_web(actor)
            orden = self._repository.lock_order(cursor, orden_id)
            effective_area = area_responsable_id or orden["area_responsable_id"]
            if area_responsable_id is not None:
                self._repository.validate_area(cursor, area_responsable_id)
            req_caps = self._repository.get_order_required_capacities(cursor, orden_id)
            items = self._repository.evaluate_squads(
                cursor,
                area_responsable_id=effective_area,
                required_caps=req_caps,
                reporte_zona_id=orden["reporte_zona_id"],
            )
            return {
                "orden_id": orden_id,
                "area_responsable_id": effective_area,
                "capacidades_requeridas": req_caps,
                "items": items,
            }

    def assign_squad(self, orden_id: UUID, payload: OrderAssignInput) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_staff_web(actor)
            if payload.area_responsable_id is not None:
                self._repository.validate_area(cursor, payload.area_responsable_id)
            orden = self._repository.lock_order(cursor, orden_id)
            self._repository.assign_squad(
                cursor,
                orden=orden,
                cuadrilla_id=payload.cuadrilla_id,
                area_responsable_id=payload.area_responsable_id,
                actor_id=actor["id"],
                observacion=payload.observacion,
            )
            return self._repository.get_order_detail(cursor, orden_id)

    def list_my_squad_orders(self) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_squad_mobile(actor)
            return {"items": self._repository.list_orders_for_squad_member(cursor, actor["id"])}

    def get_my_squad_order_detail(self, orden_id: UUID) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_squad_mobile(actor)
            detail = self._repository.get_order_detail(cursor, orden_id)
            if not self._repository.is_squad_member(cursor, detail["cuadrilla_id"], actor["id"]):
                raise OrderForbidden
            return detail

    def _require_assigned_squad_member(self, cursor, orden_id: UUID, actor: dict) -> dict:
        self._require_squad_mobile(actor)
        orden = self._repository.lock_order(cursor, orden_id)
        if not self._repository.is_squad_member(cursor, orden["cuadrilla_id"], actor["id"]):
            raise OrderForbidden
        return orden

    def accept_my_order(self, orden_id: UUID) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            orden = self._require_assigned_squad_member(cursor, orden_id, actor)
            self._repository.accept_order(cursor, orden, actor["id"])
            return self._repository.get_order_detail(cursor, orden_id)

    def start_activity(self, orden_id: UUID, actividad_id: UUID) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            orden = self._require_assigned_squad_member(cursor, orden_id, actor)
            act = self._repository.lock_activity(cursor, orden_id, actividad_id)
            self._repository.start_activity(cursor, orden, act, actor["id"])
            return self._repository.get_order_detail(cursor, orden_id)

    def pause_activity(self, orden_id: UUID, actividad_id: UUID, payload: ActivityPauseInput) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            orden = self._require_assigned_squad_member(cursor, orden_id, actor)
            act = self._repository.lock_activity(cursor, orden_id, actividad_id)
            self._repository.pause_activity(cursor, orden, act, actor["id"], payload.motivo)
            return self._repository.get_order_detail(cursor, orden_id)

    def resume_activity(self, orden_id: UUID, actividad_id: UUID) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            orden = self._require_assigned_squad_member(cursor, orden_id, actor)
            act = self._repository.lock_activity(cursor, orden_id, actividad_id)
            self._repository.resume_activity(cursor, orden, act, actor["id"])
            return self._repository.get_order_detail(cursor, orden_id)

    def finish_activity(self, orden_id: UUID, actividad_id: UUID, payload: ActivityFinishInput) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            orden = self._require_assigned_squad_member(cursor, orden_id, actor)
            act = self._repository.lock_activity(cursor, orden_id, actividad_id)
            self._repository.finish_activity(cursor, orden, act, actor["id"], payload.observacion)
            return self._repository.get_order_detail(cursor, orden_id)

    def upload_activity_evidence(
        self,
        orden_id: UUID,
        actividad_id: UUID,
        momento: str,
        photo_bytes: bytes,
        photo_name: str | None,
        photo_mime: str | None,
        idempotency_key: str | None = None,
    ) -> dict:
        clean_moment = (momento or "").strip().lower()
        if clean_moment not in {"antes", "durante", "despues"}:
            raise OrderRuleError("El momento de la evidencia debe ser antes, durante o despues.")
        if not photo_bytes:
            raise OrderRuleError("El archivo de fotografía está vacío.")

        parsed_key: UUID | None = None
        content_hash: str | None = None
        if idempotency_key is not None and idempotency_key.strip():
            try:
                parsed_key = UUID(idempotency_key.strip())
            except ValueError:
                raise OrderRuleError("La clave de idempotencia debe ser un UUID válido.") from None
            content_hash = hashlib.sha256(photo_bytes).hexdigest()

        uploaded_bucket: str | None = None
        object_path: str | None = None

        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_assigned_squad_member(cursor, orden_id, actor)
            act = self._repository.lock_activity(cursor, orden_id, actividad_id)
            if parsed_key is not None:
                existing = self._repository.find_activity_evidence_by_idempotency(
                    cursor, actividad_id, actor["id"], parsed_key
                )
                if existing is not None:
                    if existing["momento"] != clean_moment or existing["idempotencia_hash"] != content_hash:
                        raise OrderConflict("La clave de idempotencia ya fue utilizada con otra fotografía o momento.")
                    return {
                        "id": existing["id"],
                        "actividad_id": existing["actividad_id"],
                        "momento": existing["momento"],
                        "nombre_archivo": existing["nombre_archivo"],
                        "mime_type": existing["mime_type"],
                        "tamano_bytes": existing["tamano_bytes"],
                        "creado_en": existing["creado_en"],
                    }
            if act["estado_codigo"] in {"finalizada", "cancelada"}:
                raise OrderConflict("No se pueden adjuntar evidencias a una actividad finalizada o cancelada.")

            tipo_id, allowed_mimes, max_bytes = self._reportes_repo.active_evidence_policy(cursor)
            mime = (photo_mime or "").strip().lower()
            if mime not in allowed_mimes:
                raise OrderRuleError("Formato de fotografía no admitido por la parametrización vigente.")
            if not _valid_image_signature(photo_bytes, mime):
                raise OrderRuleError("El contenido del archivo no corresponde a una imagen válida.")
            field_max_bytes = min(max_bytes, 5 * 1024 * 1024)
            if len(photo_bytes) > field_max_bytes:
                raise OrderRuleError("La fotografía supera el tamaño máximo permitido (5 MiB).")

            ext = Path(photo_name or "evidencia.jpg").suffix.lower() or ".jpg"
            if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
                ext = ".png" if mime == "image/png" else ".jpg"
            object_path = f"ordenes/{orden_id}/actividades/{actividad_id}/{uuid4().hex}{ext}"
            uploaded_bucket = self._storage.upload_object(object_path, photo_bytes, mime)
            evidence_data = {
                "tipo_evidencia_id": tipo_id,
                "bucket": uploaded_bucket,
                "object_path": object_path,
                "nombre_archivo": Path(photo_name or f"campo{ext}").name[:120],
                "mime_type": mime,
                "tamano_bytes": len(photo_bytes),
                "idempotencia_clave": parsed_key,
                "idempotencia_hash": content_hash,
            }
            try:
                return self._repository.add_activity_evidence(
                    cursor, orden_id, actividad_id, actor["id"], clean_moment, evidence_data, act["titulo"]
                )
            except Exception:
                if uploaded_bucket and object_path:
                    self._storage.delete_object(uploaded_bucket, object_path)
                raise

    def download_activity_evidence(self, orden_id: UUID, evidencia_id: UUID) -> tuple[bytes, str, str]:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            if actor["rol"] in {"funcionario", "administrador"} and self._channel == "web":
                pass
            elif actor["rol"] == "cuadrilla" and self._channel == "movil":
                orden = self._repository.lock_order(cursor, orden_id)
                if not self._repository.is_squad_member(cursor, orden["cuadrilla_id"], actor["id"]):
                    raise OrderForbidden
            else:
                raise PermissionDenied
            ev = self._repository.get_activity_evidence(cursor, orden_id, evidencia_id)
        data = self._storage.download_object(ev["bucket"], ev["object_path"])
        return data, ev["mime_type"], ev["nombre_archivo"]
