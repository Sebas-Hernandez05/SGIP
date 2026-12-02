"""RF-002 HTTP transport, credentials and session responses."""

from dataclasses import dataclass
import hashlib
import hmac
import os
import re
import secrets
import time
from typing import Annotated, cast

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.core.config import cors_origins
from app.core.database import DatabaseUnavailable
from app.repositories.sessions import ABSOLUTE_LIFETIME, SessionRejected, SessionsRepository
from app.schemas.sessions import Channel, Credentials, MobileSessionPublic, SessionPublic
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


def _production_channel_verified(request: Request, channel: Channel) -> bool:
    if os.getenv("APP_ENV") != "production":
        return False
    if channel != "web":
        # Mobile production requires native Play Integrity / App Attest (not supported in Expo Go).
        return False
    secret = os.getenv("SGIP_WEB_CANAL_SECRET", "").encode("utf-8")
    if len(secret) < 32:
        return False
    ts_vals = request.headers.getlist("x-sgip-canal-ts")
    sig_vals = request.headers.getlist("x-sgip-canal-firma")
    origins = request.headers.getlist("origin")
    if len(ts_vals) != 1 or len(sig_vals) != 1 or len(origins) != 1:
        return False
    try:
        ts = int(ts_vals[0])
    except ValueError:
        return False
    if abs(int(time.time()) - ts) > 60:
        return False
    target = f"{request.url.path}?{request.url.query}" if request.url.query else request.url.path
    expected = hmac.new(
        secret,
        f"web:{ts}:{origins[0]}:{request.method.upper()}:{target}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return secrets.compare_digest(sig_vals[0].lower(), expected)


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
    verified = _qa_verified(request, channel) or _production_channel_verified(request, channel)
    return SessionAccess(channel, verified)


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


@router.post("", status_code=status.HTTP_201_CREATED, response_model=SessionPublic | MobileSessionPublic)
def login(
    payload: Credentials,
    request: Request,
    response: Response,
    access: Annotated[SessionAccess, Depends(get_access)],
    service: Annotated[SessionService, Depends(get_service)],
):
    response.headers.update(NO_STORE)
    if request.headers.getlist("authorization") or (access.channel == "movil" and COOKIE_NAME in request.cookies):
        raise security_problem(401, UNAUTHORIZED)
    try:
        session, token = service.login(str(payload.correo), payload.contrasena, access.channel, access.verified)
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
    token = presented_token(request, access.channel)
    try:
        return service.current(token, access.channel, access.verified, revoke=revoke)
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
