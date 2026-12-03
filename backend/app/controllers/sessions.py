"""RF-002 HTTP transport, credentials and session responses."""

from dataclasses import dataclass
import hashlib
import hmac
import os
import re
import secrets
import time
from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.core.android_attestation import (
    AttestationError,
    authorized_android_config,
    verify_android_attestation,
    verify_mobile_pop_signature,
)
from app.core.config import cors_origins
from app.core.database import DatabaseUnavailable
from app.repositories.sessions import ABSOLUTE_LIFETIME, SessionRejected, SessionsRepository
from app.schemas.sessions import (
    Channel,
    Credentials,
    DeviceRevokeInput,
    MobileAttestationInput,
    MobileChallengePublic,
    MobileDevicePublic,
    MobileSessionPublic,
    SessionPublic,
)
from app.services.sessions import ChannelDenied, SessionService

COOKIE_NAME = "__Host-sgip_session"
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")
NO_STORE = {"Cache-Control": "no-store"}
UNAUTHORIZED = "No se pudo autenticar la sesión."
CHANNEL_DENIED = "El acceso no está permitido en este canal."
UNAVAILABLE = "El servicio no está disponible. Intenta más tarde."

router = APIRouter(prefix="/api/v1/sesiones", tags=["sesiones"])


@dataclass(frozen=True)
class SessionAccess:
    channel: Channel
    verified: bool
    device_id: UUID | None = None


def security_problem(code: int, message: str) -> HTTPException:
    return HTTPException(status_code=code, detail=message, headers=NO_STORE)


def _qa_verified(request: Request, channel: Channel) -> bool:
    if os.getenv("APP_ENV") != "qa":
        return False
    values = request.headers.getlist("x-sgip-qa-canal")
    web_key = os.getenv("SGIP_QA_WEB_KEY", "").encode("utf-8")
    mobile_key = os.getenv("SGIP_QA_MOVIL_KEY", "").encode("utf-8")
    if len(values) != 1 or min(len(web_key), len(mobile_key)) < 32 or secrets.compare_digest(web_key, mobile_key):
        return False
    expected = web_key if channel == "web" else mobile_key
    return secrets.compare_digest(values[0].encode("utf-8"), expected)


def _production_mobile_verified(request: Request) -> UUID | None:
    if os.getenv("APP_ENV") != "production":
        return None
    cfg = authorized_android_config()
    if cfg is None:
        return None
    auth_pkg, auth_signer = cfg
    dev_vals = request.headers.getlist("x-sgip-dispositivo-id")
    ts_vals = request.headers.getlist("x-sgip-movil-ts")
    nonce_vals = request.headers.getlist("x-sgip-movil-nonce")
    sig_vals = request.headers.getlist("x-sgip-movil-firma")
    if len(dev_vals) != 1 or len(ts_vals) != 1 or len(nonce_vals) != 1 or len(sig_vals) != 1:
        return None
    try:
        device_id = UUID(dev_vals[0].strip())
        ts = int(ts_vals[0])
    except ValueError:
        return None
    nonce = nonce_vals[0].strip()
    if len(nonce) < 16 or len(nonce) > 128 or abs(int(time.time()) - ts) > 60:
        return None

    repo = SessionsRepository()
    device = repo.get_attested_device(device_id)
    if (
        device is None
        or device["revocado_en"] is not None
        or device["paquete_android"] != auth_pkg
        or device["certificado_firma_sha256"] != auth_signer
    ):
        return None

    target = f"{request.url.path}?{request.url.query}" if request.url.query else request.url.path
    msg = f"movil:{ts}:{nonce}:{request.method.upper()}:{target}".encode("utf-8")
    if not verify_mobile_pop_signature(device["clave_publica_pem"], msg, sig_vals[0].strip()):
        return None

    nonce_hash = hashlib.sha256(nonce.encode("utf-8")).hexdigest()
    if not repo.consume_mobile_nonce(device_id, nonce_hash):
        return None
    return device_id


def _production_channel_verified(request: Request, channel: Channel) -> tuple[bool, UUID | None]:
    if os.getenv("APP_ENV") != "production":
        return False, None
    if channel == "movil":
        dev_id = _production_mobile_verified(request)
        return (dev_id is not None), dev_id
    secret = os.getenv("SGIP_WEB_CANAL_SECRET", "").encode("utf-8")
    if len(secret) < 32:
        return False, None
    ts_vals = request.headers.getlist("x-sgip-canal-ts")
    sig_vals = request.headers.getlist("x-sgip-canal-firma")
    origins = request.headers.getlist("origin")
    if len(ts_vals) != 1 or len(sig_vals) != 1 or len(origins) != 1:
        return False, None
    try:
        ts = int(ts_vals[0])
    except ValueError:
        return False, None
    if abs(int(time.time()) - ts) > 60:
        return False, None
    target = f"{request.url.path}?{request.url.query}" if request.url.query else request.url.path
    expected = hmac.new(
        secret,
        f"web:{ts}:{origins[0]}:{request.method.upper()}:{target}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return secrets.compare_digest(sig_vals[0].lower(), expected), None


def get_access(request: Request) -> SessionAccess:
    values = request.headers.getlist("x-sgip-canal")
    if len(values) != 1 or values[0] not in ("web", "movil"):
        raise security_problem(403, CHANNEL_DENIED)
    channel = cast(Channel, values[0])
    origins = request.headers.getlist("origin")
    if channel == "web":
        # Requests with a browser origin must match the explicit allowlist. A
        # same-origin GET can omit Origin but still needs X-SGIP-Canal.
        if (request.method != "GET" or origins) and (len(origins) != 1 or origins[0] not in cors_origins()):
            raise security_problem(403, CHANNEL_DENIED)
    elif origins:
        raise security_problem(403, CHANNEL_DENIED)
    if _qa_verified(request, channel):
        return SessionAccess(channel, True, None)
    prod_ok, device_id = _production_channel_verified(request, channel)
    return SessionAccess(channel, prod_ok, device_id)


def get_service() -> SessionService:
    return SessionService(SessionsRepository())


def presented_token(request: Request, channel: Channel) -> str:
    authorization = request.headers.getlist("authorization")
    if channel == "web":
        if authorization:
            raise security_problem(401, UNAUTHORIZED)
        token = request.cookies.get(COOKIE_NAME, "")
    else:
        if COOKIE_NAME in request.cookies or len(authorization) != 1:
            raise security_problem(401, UNAUTHORIZED)
        scheme, _, token = authorization[0].partition(" ")
        if scheme.lower() != "bearer":
            raise security_problem(401, UNAUTHORIZED)
    if not TOKEN_PATTERN.fullmatch(token):
        raise security_problem(401, UNAUTHORIZED)
    return token


def _require_mobile_bootstrap_channel(request: Request) -> None:
    values = request.headers.getlist("x-sgip-canal")
    if len(values) != 1 or values[0] != "movil" or request.headers.getlist("origin"):
        raise security_problem(403, CHANNEL_DENIED)


@router.post("/movil/desafio", status_code=status.HTTP_201_CREATED, response_model=MobileChallengePublic)
def issue_mobile_attestation_challenge(request: Request, response: Response):
    response.headers.update(NO_STORE)
    _require_mobile_bootstrap_channel(request)
    challenge = secrets.token_urlsafe(32)
    challenge_hash = hashlib.sha256(challenge.encode("utf-8")).hexdigest()
    try:
        row = SessionsRepository().create_attestation_challenge(challenge_hash)
    except DatabaseUnavailable:
        raise security_problem(503, UNAVAILABLE) from None
    return MobileChallengePublic(desafio=challenge, expira_en=row["expira_en"])


@router.post("/movil/registrar-dispositivo", status_code=status.HTTP_201_CREATED, response_model=MobileDevicePublic)
def register_mobile_attested_device(
    payload: MobileAttestationInput,
    request: Request,
    response: Response,
):
    response.headers.update(NO_STORE)
    _require_mobile_bootstrap_channel(request)
    cfg = authorized_android_config()
    if cfg is None:
        raise security_problem(503, UNAVAILABLE)
    auth_pkg, auth_signer = cfg
    challenge_hash = hashlib.sha256(payload.desafio.encode("utf-8")).hexdigest()
    repo = SessionsRepository()
    try:
        if not repo.consume_attestation_challenge(challenge_hash):
            raise security_problem(403, CHANNEL_DENIED)
        verified = verify_android_attestation(
            payload.cadena_certificados_b64,
            payload.desafio.encode("utf-8"),
            auth_pkg,
            auth_signer,
        )
        device = repo.register_attested_device(
            spki_sha256=verified.spki_sha256,
            public_key_pem=verified.public_key_pem,
            package_name=verified.package_name,
            signer_sha256=verified.signer_sha256,
            security_level=verified.security_level,
            boot_state=verified.verified_boot_state,
            device_locked=verified.device_locked,
            root_sha256=verified.root_sha256,
        )
    except AttestationError:
        raise security_problem(403, CHANNEL_DENIED) from None
    except SessionRejected:
        raise security_problem(403, CHANNEL_DENIED) from None
    except DatabaseUnavailable:
        raise security_problem(503, UNAVAILABLE) from None
    return MobileDevicePublic(
        dispositivo_id=device["id"],
        nivel_seguridad="STRONGBOX" if device["nivel_seguridad"] == 2 else "TEE",
    )


@router.post("/movil/dispositivos/{dispositivo_id}/revocar", status_code=status.HTTP_204_NO_CONTENT)
def revoke_mobile_attested_device(
    dispositivo_id: UUID,
    payload: DeviceRevokeInput,
    request: Request,
    access: Annotated[SessionAccess, Depends(get_access)],
    service: Annotated[SessionService, Depends(get_service)],
):
    token = presented_token(request, access.channel)
    if access.channel != "web":
        raise security_problem(403, CHANNEL_DENIED)
    try:
        with service.authorized_transaction(token, access.channel, access.verified) as (cursor, actor, _):
            if actor["rol"] != "administrador":
                raise security_problem(403, CHANNEL_DENIED)
            revoked = SessionsRepository().revoke_attested_device(cursor, dispositivo_id, payload.motivo.strip())
            if not revoked:
                raise security_problem(404, "Dispositivo no encontrado o ya revocado.")
    except SessionRejected:
        raise security_problem(401, UNAUTHORIZED) from None
    except ChannelDenied:
        raise security_problem(403, CHANNEL_DENIED) from None
    except DatabaseUnavailable:
        raise security_problem(503, UNAVAILABLE) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT, headers=NO_STORE)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=SessionPublic | MobileSessionPublic)
def login(
    payload: Credentials,
    request: Request,
    response: Response,
    access: Annotated[SessionAccess, Depends(get_access)],
    service: Annotated[SessionService, Depends(get_service)],
):
    response.headers.update(NO_STORE)
    if os.getenv("APP_ENV") == "production" and access.channel == "movil" and not access.verified:
        raise security_problem(403, CHANNEL_DENIED)
    if request.headers.getlist("authorization") or (access.channel == "movil" and COOKIE_NAME in request.cookies):
        raise security_problem(401, UNAUTHORIZED)
    try:
        session, token = service.login(
            str(payload.correo), payload.contrasena, access.channel, access.verified, device_id=access.device_id
        )
    except SessionRejected:
        raise security_problem(401, UNAUTHORIZED) from None
    except ChannelDenied:
        raise security_problem(403, CHANNEL_DENIED) from None
    except DatabaseUnavailable:
        raise security_problem(503, UNAVAILABLE) from None
    if access.channel == "movil":
        return MobileSessionPublic(**session.model_dump(), token=token)
    response.set_cookie(
        COOKIE_NAME, token, max_age=int(ABSOLUTE_LIFETIME.total_seconds()), path="/", secure=True,
        httponly=True, samesite="lax",
    )
    return session


def _process_session(request: Request, access: SessionAccess, service: SessionService, *, revoke: bool = False):
    if os.getenv("APP_ENV") == "production" and access.channel == "movil" and not access.verified:
        raise security_problem(403, CHANNEL_DENIED)
    token = presented_token(request, access.channel)
    try:
        return service.current(
            token, access.channel, access.verified, revoke=revoke, device_id=access.device_id
        )
    except SessionRejected:
        raise security_problem(401, UNAUTHORIZED) from None
    except ChannelDenied:
        raise security_problem(403, CHANNEL_DENIED) from None
    except DatabaseUnavailable:
        raise security_problem(503, UNAVAILABLE) from None


@router.get("/actual", response_model=SessionPublic)
def current_session(
    request: Request,
    response: Response,
    access: Annotated[SessionAccess, Depends(get_access)],
    service: Annotated[SessionService, Depends(get_service)],
):
    response.headers.update(NO_STORE)
    return _process_session(request, access, service)


@router.delete("/actual", status_code=status.HTTP_204_NO_CONTENT)
def close_session(
    request: Request,
    access: Annotated[SessionAccess, Depends(get_access)],
    service: Annotated[SessionService, Depends(get_service)],
):
    _process_session(request, access, service, revoke=True)
    response = Response(status_code=status.HTTP_204_NO_CONTENT, headers=NO_STORE)
    if access.channel == "web":
        response.delete_cookie(COOKIE_NAME, path="/", secure=True, httponly=True, samesite="lax")
    return response
