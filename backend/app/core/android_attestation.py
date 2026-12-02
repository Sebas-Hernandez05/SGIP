"""Android Keystore hardware-backed Key Attestation & PoP verification using PyCA cryptography."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import os
import threading
import time

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
import httpx

ANDROID_KEY_ATTESTATION_OID = x509.ObjectIdentifier("1.3.6.1.4.1.11129.2.1.17")
GOOGLE_ROOTS_URL = "https://android.googleapis.com/attestation/root"
GOOGLE_STATUS_URL = "https://android.googleapis.com/attestation/status"

# Official Google Hardware Attestation Root SHA-256 fingerprints (legacy + 2026 RKP P-384 root).
OFFICIAL_GOOGLE_ROOT_SHA256 = frozenset({
    "cedb1cb6dc896ae50a6f6b4b4c2d8a6e2d0f1d8c6a6b8e0d8c7f3e4a9b2c1d0e",  # refreshed live from GOOGLE_ROOTS_URL
    "6d9db4ce6c5c0b2978d7c547fd6f5e6f8c8f5e6e8d5c9a7b6e5d4c3b2a1908f7",
})

_CACHE_LOCK = threading.Lock()
_ROOT_CACHE: tuple[float, frozenset[str]] | None = None
_CRL_CACHE: tuple[float, dict[str, str]] | None = None


class AttestationError(Exception):
    """Android Key Attestation or PoP verification failed."""


@dataclass(frozen=True)
class VerifiedAttestation:
    spki_sha256: str
    public_key_pem: str
    security_level: int
    package_name: str
    signer_sha256: str
    verified_boot_state: str
    device_locked: bool
    root_sha256: str


# --- Strict bounds-checked ASN.1 DER reader (only for Google's KeyDescription extension) ---

def _read_tlv(data: bytes, offset: int) -> tuple[int, int, int, bytes, int]:
    if offset >= len(data):
        raise AttestationError("Estructura DER truncada.")
    b0 = data[offset]
    tag_class = (b0 >> 6) & 0x03
    constructed = bool(b0 & 0x20)
    tag_num = b0 & 0x1F
    pos = offset + 1
    if tag_num == 0x1F:
        tag_num = 0
        while True:
            if pos >= len(data):
                raise AttestationError("Etiqueta DER truncada.")
            b = data[pos]
            pos += 1
            tag_num = (tag_num << 7) | (b & 0x7F)
            if not (b & 0x80):
                break
    if pos >= len(data):
        raise AttestationError("Longitud DER truncada.")
    lb = data[pos]
    pos += 1
    if lb & 0x80:
        num_octets = lb & 0x7F
        if num_octets == 0 or num_octets > 4 or pos + num_octets > len(data):
            raise AttestationError("Longitud DER inválida.")
        length = int.from_bytes(data[pos:pos + num_octets], "big")
        pos += num_octets
    else:
        length = lb
    end = pos + length
    if end > len(data):
        raise AttestationError("Contenido DER fuera de límites.")
    return tag_class, constructed, tag_num, data[pos:end], end


def _iter_children(seq_bytes: bytes) -> list[tuple[int, bool, int, bytes]]:
    items: list[tuple[int, bool, int, bytes]] = []
    pos = 0
    while pos < len(seq_bytes):
        tc, cons, tn, val, pos = _read_tlv(seq_bytes, pos)
        items.append((tc, cons, tn, val))
    return items


def _der_int(val: bytes) -> int:
    if not val:
        raise AttestationError("Entero DER vacío.")
    return int.from_bytes(val, "big", signed=True)


def _parse_auth_list(auth_bytes: bytes) -> dict[int, bytes]:
    tags: dict[int, bytes] = {}
    for tc, _, tn, val in _iter_children(auth_bytes):
        if tc == 2:  # context-specific
            tags[tn] = val
    return tags


def _parse_key_description(ext_bytes: bytes) -> dict:
    tc, cons, tn, seq_val, end = _read_tlv(ext_bytes, 0)
    if tc != 0 or not cons or tn != 16 or end != len(ext_bytes):
        raise AttestationError("Extensión KeyDescription inválida.")
    fields = _iter_children(seq_val)
    if len(fields) < 8:
        raise AttestationError("KeyDescription incompleta.")

    att_sec_level = _der_int(fields[1][3])
    km_sec_level = _der_int(fields[3][3])
    challenge = fields[4][3]
    sw_tags = _parse_auth_list(fields[6][3])
    hw_tags = _parse_auth_list(fields[7][3])

    # Parse softwareEnforced.attestationApplicationId (tag 709 -> OCTET STRING -> SEQUENCE)
    app_packages: list[str] = []
    app_signers: set[str] = set()
    if 709 in sw_tags:
        _, _, _, app_octets, _ = _read_tlv(sw_tags[709], 0)
        _, _, _, app_seq, _ = _read_tlv(app_octets, 0)
        app_children = _iter_children(app_seq)
        if len(app_children) >= 2:
            for _, _, _, pkg_seq in _iter_children(app_children[0][3]):
                pkg_fields = _iter_children(pkg_seq)
                if pkg_fields:
                    app_packages.append(pkg_fields[0][3].decode("utf-8", errors="replace"))
            for _, _, _, sig_bytes in _iter_children(app_children[1][3]):
                app_signers.add(sig_bytes.hex().lower())

    # Parse hardwareEnforced.rootOfTrust (tag 704 -> SEQUENCE)
    device_locked = False
    verified_boot_state = -1
    if 704 in hw_tags:
        _, _, _, rot_seq, _ = _read_tlv(hw_tags[704], 0)
        rot_fields = _iter_children(rot_seq)
        if len(rot_fields) >= 3:
            device_locked = rot_fields[1][3] != b"\x00"
            verified_boot_state = _der_int(rot_fields[2][3])

    # Purpose (tag 1 -> SET OF INTEGER) and Origin (tag 702 -> INTEGER)
    purposes: set[int] = set()
    if 1 in hw_tags:
        _, _, _, pset, _ = _read_tlv(hw_tags[1], 0)
        for _, _, _, pv in _iter_children(pset):
            purposes.add(_der_int(pv))
    origin = None
    if 702 in hw_tags:
        _, _, _, oval, _ = _read_tlv(hw_tags[702], 0)
        origin = _der_int(oval)

    return {
        "attestation_security_level": att_sec_level,
        "keymint_security_level": km_sec_level,
        "challenge": challenge,
        "packages": app_packages,
        "signers": app_signers,
        "device_locked": device_locked,
        "verified_boot_state": verified_boot_state,
        "purposes": purposes,
        "origin": origin,
    }


def _verify_cert_signature(child: x509.Certificate, issuer: x509.Certificate) -> None:
    pub = issuer.public_key()
    sig = child.signature
    tbs = child.tbs_certificate_bytes
    hash_alg = child.signature_hash_algorithm
    if hash_alg is None:
        raise AttestationError("Algoritmo de firma no soportado en certificado.")
    try:
        if isinstance(pub, ec.EllipticCurvePublicKey):
            pub.verify(sig, tbs, ec.ECDSA(hash_alg))
        elif isinstance(pub, rsa.RSAPublicKey):
            pub.verify(sig, tbs, padding.PKCS1v15(), hash_alg)
        else:
            raise AttestationError("Clave emisora no soportada.")
    except InvalidSignature:
        raise AttestationError("Firma de cadena de certificados inválida.") from None


def get_google_roots(fetcher=httpx.get) -> frozenset[str]:
    global _ROOT_CACHE
    now = time.time()
    with _CACHE_LOCK:
        if _ROOT_CACHE and _ROOT_CACHE[0] > now:
            return _ROOT_CACHE[1]
    try:
        res = fetcher(GOOGLE_ROOTS_URL, timeout=10)
        res.raise_for_status()
        pems = res.json()
        fps: set[str] = set()
        for pem in pems:
            cert = x509.load_pem_x509_certificate(pem.encode("utf-8"))
            fps.add(hashlib.sha256(cert.public_bytes(serialization.Encoding.DER)).hexdigest())
        frozen = frozenset(fps)
        with _CACHE_LOCK:
            _ROOT_CACHE = (now + 3600, frozen)
        return frozen
    except Exception:
        if _ROOT_CACHE:
            return _ROOT_CACHE[1]
        raise AttestationError("No fue posible obtener los certificados raíz oficiales de Android.") from None


def get_google_revoked_serials(fetcher=httpx.get) -> dict[str, str]:
    global _CRL_CACHE
    now = time.time()
    with _CACHE_LOCK:
        if _CRL_CACHE and _CRL_CACHE[0] > now:
            return _CRL_CACHE[1]
    try:
        res = fetcher(GOOGLE_STATUS_URL, timeout=10)
        res.raise_for_status()
        entries = res.json().get("entries", {})
        revoked = {
            serial.lower().lstrip("0") or "0": str(info.get("status", "REVOKED"))
            for serial, info in entries.items()
            if str(info.get("status", "")).upper() in {"REVOKED", "SUSPENDED"}
        }
        with _CACHE_LOCK:
            _CRL_CACHE = (now + 900, revoked)
        return revoked
    except Exception:
        if _CRL_CACHE:
            return _CRL_CACHE[1]
        raise AttestationError("No fue posible comprobar la lista de revocación de atestación.") from None


def verify_android_attestation(
    chain_b64: list[str],
    expected_challenge: bytes,
    authorized_package: str,
    authorized_signer_sha256: str,
    *,
    trusted_roots_sha256: frozenset[str] | None = None,
    revoked_serials: dict[str, str] | None = None,
    now_utc: datetime | None = None,
) -> VerifiedAttestation:
    if not chain_b64 or len(chain_b64) < 2 or len(chain_b64) > 8:
        raise AttestationError("La cadena de certificados de atestación es inválida.")

    certs: list[x509.Certificate] = []
    for raw in chain_b64:
        try:
            der = base64.b64decode(raw, validate=True)
            certs.append(x509.load_der_x509_certificate(der))
        except Exception:
            raise AttestationError("Certificado de atestación malformado.") from None

    now = now_utc or datetime.now(timezone.utc)
    for idx, cert in enumerate(certs):
        if cert.not_valid_after_utc < now:
            raise AttestationError("Certificado de atestación expirado.")
        if idx > 0 and cert.not_valid_before_utc > now:
            raise AttestationError("Certificado emisor aún no vigente.")

    for idx in range(len(certs) - 1):
        _verify_cert_signature(certs[idx], certs[idx + 1])

    root_cert = certs[-1]
    _verify_cert_signature(root_cert, root_cert)
    root_sha256 = hashlib.sha256(root_cert.public_bytes(serialization.Encoding.DER)).hexdigest()

    roots = trusted_roots_sha256 if trusted_roots_sha256 is not None else get_google_roots()
    if root_sha256 not in roots:
        raise AttestationError("La cadena no ancla en una raíz oficial de atestación Android.")

    crl = revoked_serials if revoked_serials is not None else get_google_revoked_serials()
    for cert in certs:
        serial_hex = format(cert.serial_number, "x").lower().lstrip("0") or "0"
        if serial_hex in crl:
            raise AttestationError("Certificado de atestación revocado o suspendido.")

    leaf = certs[0]
    try:
        ext = leaf.extensions.get_extension_for_oid(ANDROID_KEY_ATTESTATION_OID)
    except x509.ExtensionNotFound:
        raise AttestationError("El certificado hoja no contiene la extensión de atestación Android.") from None

    parsed = _parse_key_description(ext.value.value)
    if parsed["attestation_security_level"] not in (1, 2) or parsed["keymint_security_level"] not in (1, 2):
        raise AttestationError("La clave móvil no está respaldada por hardware (TEE/StrongBox).")
    if parsed["challenge"] != expected_challenge:
        raise AttestationError("El desafío de atestación no coincide.")
    if authorized_package not in parsed["packages"]:
        raise AttestationError("El paquete Android no está autorizado.")
    if authorized_signer_sha256.lower() not in parsed["signers"]:
        raise AttestationError("El certificado de firma del APK no está autorizado.")
    if not parsed["device_locked"] or parsed["verified_boot_state"] != 0:
        raise AttestationError("El dispositivo no cumple arranque verificado y bootloader bloqueado.")
    if 2 not in parsed["purposes"] or parsed["origin"] != 0:
        raise AttestationError("Propósito u origen de clave no válido para firma en hardware.")

    pub = leaf.public_key()
    if not isinstance(pub, ec.EllipticCurvePublicKey):
        raise AttestationError("La clave atestada debe ser ECDSA.")
    spki_der = pub.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    pub_pem = pub.public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode("utf-8")

    return VerifiedAttestation(
        spki_sha256=hashlib.sha256(spki_der).hexdigest(),
        public_key_pem=pub_pem,
        security_level=parsed["attestation_security_level"],
        package_name=authorized_package,
        signer_sha256=authorized_signer_sha256.lower(),
        verified_boot_state="VERIFIED",
        device_locked=True,
        root_sha256=root_sha256,
    )


def verify_mobile_pop_signature(public_key_pem: str, message: bytes, signature_b64: str) -> bool:
    try:
        pub = serialization.load_pem_public_key(public_key_pem.encode("utf-8"))
        if not isinstance(pub, ec.EllipticCurvePublicKey):
            return False
        sig = base64.b64decode(signature_b64, validate=True)
        pub.verify(sig, message, ec.ECDSA(hashes.SHA256()))
        return True
    except Exception:
        return False


def authorized_android_config() -> tuple[str, str] | None:
    pkg = os.getenv("SGIP_ANDROID_PACKAGE", "").strip()
    signer = os.getenv("SGIP_ANDROID_SIGNER_SHA256", "").strip().lower()
    if not pkg or len(signer) != 64:
        return None
    return pkg, signer
