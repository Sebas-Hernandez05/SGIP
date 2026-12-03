"""Certificate-path policy and revocation-cache regression for Android D15."""
from datetime import datetime, timedelta, timezone

from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
import pytest

from app.core import android_attestation as attestation


NOW = datetime(2026, 12, 2, tzinfo=timezone.utc)


def issue_certificate(subject, key, issuer_name, issuer_key, *, ca, path_length=None,
                      can_sign=None, expires=None):
    certificate = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, subject)]))
        .issuer_name(issuer_name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(NOW - timedelta(days=1))
        .not_valid_after(expires or NOW + timedelta(days=1))
        .add_extension(x509.BasicConstraints(ca=ca, path_length=path_length), critical=True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
        .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(issuer_key.public_key()), critical=False)
        .add_extension(x509.KeyUsage(
            digital_signature=True, content_commitment=False, key_encipherment=False,
            data_encipherment=False, key_agreement=False,
            key_cert_sign=ca if can_sign is None else can_sign, crl_sign=ca,
            encipher_only=None, decipher_only=None,
        ), critical=True)
    )
    return certificate.sign(issuer_key, hashes.SHA256())


def certificate_path(*, intermediate_ca=True, intermediate_can_sign=None,
                     root_path_length=1, leaf_expires=None):
    root_key = ec.generate_private_key(ec.SECP256R1())
    root_name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, 'QA root')])
    root = issue_certificate('QA root', root_key, root_name, root_key,
                             ca=True, path_length=root_path_length)
    issuer_key = ec.generate_private_key(ec.SECP256R1())
    issuer = issue_certificate('QA issuer', issuer_key, root.subject, root_key,
                               ca=intermediate_ca, can_sign=intermediate_can_sign)
    leaf_key = ec.generate_private_key(ec.SECP256R1())
    leaf = issue_certificate('QA leaf', leaf_key, issuer.subject, issuer_key,
                             ca=False, expires=leaf_expires)
    return [leaf, issuer, root]


def test_valid_certificate_path():
    attestation._verify_certificate_path(certificate_path(), NOW)


@pytest.mark.parametrize('options', [
    {'intermediate_ca': False},
    {'intermediate_can_sign': False},
    {'root_path_length': 0},
    {'leaf_expires': NOW - timedelta(seconds=1)},
])
def test_rejects_invalid_certificate_path(options):
    with pytest.raises(attestation.AttestationError):
        attestation._verify_certificate_path(certificate_path(**options), NOW)


def test_expired_revocation_cache_requires_successful_refresh(monkeypatch):
    monkeypatch.setattr(attestation, '_CRL_CACHE', (0, {}))

    def unavailable(*args, **kwargs):
        raise OSError('QA provider unavailable')

    with pytest.raises(attestation.AttestationError):
        attestation.get_google_revoked_serials(fetcher=unavailable)
