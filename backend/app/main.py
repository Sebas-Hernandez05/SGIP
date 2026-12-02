"""Central API used by the SGIP web and mobile clients."""
import os
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.httpsredirect import HTTPSRedirectMiddleware
from app.controllers.accounts import router as accounts_router
from app.controllers.citizens import router as citizens_router
from app.controllers.duplicados import router as duplicados_router
from app.controllers.ia import router as ia_router
from app.controllers.notificaciones import router as notificaciones_router
from app.controllers.ordenes import router as ordenes_router
from app.controllers.parametrizacion import router as parametrizacion_router
from app.controllers.reaperturas import router as reaperturas_router
from app.controllers.reportes import router as reportes_router
from app.controllers.seguimiento import router as seguimiento_router
from app.controllers.sessions import router as sessions_router
from app.core.config import cors_origins

app = FastAPI(title="SGIP API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "Authorization", "X-SGIP-Canal"],
)
if os.getenv("APP_ENV") == "production":
    app.add_middleware(HTTPSRedirectMiddleware)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, error: RequestValidationError):
    # Default errors include submitted input, which may contain a password.
    details = [{"loc": list(item["loc"]), "type": item["type"], "msg": "Revisa el valor de este campo."} for item in error.errors()]
    return JSONResponse(status_code=422, content={"detail": details}, headers={"Cache-Control": "no-store"})


app.include_router(citizens_router)
app.include_router(sessions_router)
app.include_router(accounts_router)
app.include_router(parametrizacion_router)
app.include_router(reportes_router)
app.include_router(duplicados_router)
app.include_router(ia_router)
app.include_router(ordenes_router)
app.include_router(notificaciones_router)
app.include_router(reaperturas_router)
app.include_router(seguimiento_router)
