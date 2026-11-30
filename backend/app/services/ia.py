"""Business logic for Gemini-assisted report classification (RF-030..RF-036, CU-06)."""

from __future__ import annotations

import os
from uuid import UUID

from app.core.gemini import DEFAULT_GEMINI_MODEL, PROMPT_VERSION, GeminiClassifierClient, GeminiError
from app.core.storage import StorageUnavailable, SupabaseStorageClient
from app.repositories.duplicados import DuplicadosRepository
from app.repositories.ia import (
    IARepository, RecommendationConflict, RecommendationRuleError,
)
from app.repositories.reportes import ReportesRepository
from app.schemas.ia import RecommendationDecisionInput
from app.services.accounts import PermissionDenied
from app.services.sessions import SessionService


class IAService:
    def __init__(
        self,
        repository: IARepository,
        reportes_repo: ReportesRepository,
        storage: SupabaseStorageClient,
        gemini: GeminiClassifierClient,
        sessions: SessionService,
        token: str | None,
        channel: str,
        verified: bool,
    ) -> None:
        self._repository = repository
        self._reportes_repo = reportes_repo
        self._storage = storage
        self._gemini = gemini
        self._sessions = sessions
        self._token = token
        self._channel = channel
        self._verified = verified

    def _require_staff_web(self, actor: dict) -> None:
        if actor["rol"] not in {"funcionario", "administrador"} or self._channel != "web":
            raise PermissionDenied

    def list_recommendations(self, decision: str | None = None) -> dict:
        if decision is not None and decision not in {"PENDIENTE", "ACEPTADA", "MODIFICADA", "RECHAZADA"}:
            raise RecommendationRuleError("Filtro de decisión inválido.")
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_staff_web(actor)
            return {"items": self._repository.list_recommendations(cursor, decision)}

    def get_report_ai_state(self, report_id: UUID) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_staff_web(actor)
            return self._repository.get_report_ai_state(cursor, report_id)

    def recommend(self, report_id: UUID) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_staff_web(actor)
            report = self._repository.get_report_for_ai(cursor, report_id)
            categorias, prioridades = self._repository.active_catalogs(cursor)
            if not categorias or not prioridades:
                raise RecommendationRuleError(
                    "Debe existir al menos una categoría y una prioridad activa para solicitar asistencia de IA."
                )

            desc = (report["descripcion"] or "").strip()
            evidencias = report["evidencias"]
            if not desc and not evidencias:
                raise RecommendationRuleError("El reporte no tiene descripción ni fotografía para analizar.")

            anonymized_payload = {
                "codigo_reporte": report["codigo"],
                "ubicacion_referencia": (report["ubicacion_texto"] or "")[:160],
                "zona_actual": report["zona_nombre"],
                "descripcion": desc[:2000],
                "solo_fotografia": len(desc) == 0,
                "cantidad_evidencias": len(evidencias),
            }
            configured_model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
            execution_id = self._repository.create_execution(
                cursor,
                report_id,
                actor["id"],
                configured_model,
                anonymized_payload,
                PROMPT_VERSION,
            )

        images: list[tuple[bytes, str]] = []
        try:
            for ev in evidencias[:2]:
                if ev["mime_type"] in {"image/jpeg", "image/png", "image/webp"}:
                    content = self._storage.download_object(ev["bucket"], ev["object_path"])
                    images.append((content, ev["mime_type"]))
            result = self._gemini.classify_report(
                anonymized_payload=anonymized_payload,
                categorias=categorias,
                prioridades=prioridades,
                images=images,
            )
        except StorageUnavailable as exc:
            with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, _, _):
                self._repository.finish_execution_failure(cursor, execution_id, "EVIDENCIA_NO_DISPONIBLE", str(exc))
            raise
        except GeminiError as exc:
            with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, _, _):
                self._repository.finish_execution_failure(cursor, execution_id, exc.code, exc.message)
            raise

        cat_by_name = {c["nombre"].strip().lower(): c["id"] for c in categorias}
        prio_by_name = {p["nombre"].strip().lower(): p["id"] for p in prioridades}
        cat_id = cat_by_name.get(result.categoria_nombre.strip().lower())
        prio_id = prio_by_name.get(result.prioridad_nombre.strip().lower())

        if cat_id is None or prio_id is None:
            with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, _, _):
                self._repository.finish_execution_failure(
                    cursor,
                    execution_id,
                    "CATALOGO_INVALIDO",
                    "La respuesta de IA propuso una categoría o prioridad fuera del catálogo activo.",
                )
            raise GeminiError(
                "CATALOGO_INVALIDO",
                "La IA propuso una categoría o prioridad inexistente en el catálogo activo.",
                http_status=502,
            )

        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, _, _):
            self._repository.finish_execution_success(cursor, execution_id, result.respuesta_original)
            rec_id = self._repository.create_recommendation(
                cursor,
                execution_id,
                report_id,
                cat_id,
                prio_id,
                result.confianza,
                result.resumen,
                result.justificacion,
            )
            return self._repository.get_recommendation_detail(cursor, rec_id)

    def decide(self, recommendation_id: UUID, payload: RecommendationDecisionInput) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_staff_web(actor)
            rec = self._repository.lock_recommendation(cursor, recommendation_id)

            if payload.decision == "RECHAZADA":
                cat_conf = None
                prio_conf = None
                res_conf = None
            elif payload.decision == "ACEPTADA":
                cat_conf = payload.categoria_id or rec["categoria_sugerida_id"]
                prio_conf = payload.prioridad_id if payload.prioridad_id is not None else rec["prioridad_sugerida_id"]
                res_conf = (
                    payload.resumen_confirmado
                    if payload.resumen_confirmado is not None
                    else rec["resumen_sugerido"]
                )
            else:  # MODIFICADA
                if payload.categoria_id is None:
                    raise RecommendationRuleError("Para modificar una recomendación debes seleccionar la categoría definitiva.")
                cat_conf = payload.categoria_id
                prio_conf = payload.prioridad_id
                res_conf = payload.resumen_confirmado

            if rec["decision"] != "PENDIENTE":
                same_actor = rec["revisado_por_id"] == actor["id"]
                same_decision = rec["decision"] == payload.decision
                same_values = (
                    rec["categoria_confirmada_id"] == cat_conf
                    and rec["prioridad_confirmada_id"] == prio_conf
                    and rec["resumen_confirmado"] == res_conf
                    and rec["observacion_revision"] == payload.observacion_revision
                )
                if same_actor and same_decision and same_values:
                    return self._repository.get_recommendation_detail(cursor, recommendation_id)
                raise RecommendationConflict(
                    "Esta recomendación ya fue resuelta previamente con una decisión distinta."
                )

            if payload.decision in {"ACEPTADA", "MODIFICADA"}:
                if cat_conf is None:
                    raise RecommendationRuleError("Se requiere una categoría válida para confirmar la clasificación.")
                duplicados = DuplicadosRepository()
                duplicados.lock_report_owner(cursor, rec["reporte_id"])
                report_summary = self._reportes_repo.get_summary(cursor, rec["reporte_id"])
                self._repository.record_decision(
                    cursor,
                    recommendation_id,
                    actor["id"],
                    rec["reporte_id"],
                    rec["ejecucion_id"],
                    payload.decision,
                    cat_conf,
                    prio_conf,
                    res_conf,
                    payload.observacion_revision,
                    report_summary["estado_codigo"],
                )
                self._reportes_repo.classify(
                    cursor,
                    rec["reporte_id"],
                    actor["id"],
                    cat_conf,
                    prio_conf,
                    payload.zona_id,
                    "clasificado",
                    payload.observacion_revision,
                )
                duplicados.reconcile_report(cursor, rec["reporte_id"])
            else:
                report_summary = self._reportes_repo.get_summary(cursor, rec["reporte_id"])
                self._repository.record_decision(
                    cursor,
                    recommendation_id,
                    actor["id"],
                    rec["reporte_id"],
                    rec["ejecucion_id"],
                    "RECHAZADA",
                    None,
                    None,
                    None,
                    payload.observacion_revision,
                    report_summary["estado_codigo"],
                )

            return self._repository.get_recommendation_detail(cursor, recommendation_id)
