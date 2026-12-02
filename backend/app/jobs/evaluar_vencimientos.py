"""Standalone CLI job for external cron schedulers when FastAPI is suspended in production."""

import json
import sys

from app.services.indicadores import run_scheduled_overdue_evaluation


def main() -> int:
    result = run_scheduled_overdue_evaluation()
    if result is None:
        print(json.dumps({"ok": False, "detail": "No fue posible ejecutar la evaluación de vencimientos."}))
        return 1
    payload = {
        "ok": True,
        "evaluado_en": result["evaluado_en"].isoformat(),
        "ordenes_vencidas_detectadas": result["ordenes_vencidas_detectadas"],
        "notificaciones_nuevas": result["notificaciones_nuevas"],
        "destinatarios_notificados": result["destinatarios_notificados"],
    }
    print(json.dumps(payload))
    return 0


if __name__ == "__main__":
    sys.exit(main())
