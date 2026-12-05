"""Private Supabase Storage client executed exclusively in the central API."""

import os
from dataclasses import dataclass

import httpx


class StorageUnavailable(Exception):
    """Supabase Storage is unconfigured or returned an error."""


@dataclass(frozen=True)
class StorageConfig:
    url: str
    secret_key: str
    bucket: str


class SupabaseStorageClient:
    def _config(self) -> StorageConfig:
        url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
        key = (os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
        bucket = os.getenv("SUPABASE_STORAGE_BUCKET", "sgip-evidencias").strip()
        if not url or not key or not bucket:
            raise StorageUnavailable("El almacenamiento de evidencias no está configurado.")
        return StorageConfig(url=url, secret_key=key, bucket=bucket)

    def _headers(self, key: str, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers: dict[str, str] = {"apikey": key}
        if not key.startswith("sb_secret_"):
            headers["Authorization"] = f"Bearer {key}"
        if extra:
            headers.update(extra)
        return headers

    def upload_object(self, object_path: str, content: bytes, mime_type: str) -> str:
        cfg = self._config()
        endpoint = f"{cfg.url}/storage/v1/object/{cfg.bucket}/{object_path}"
        try:
            res = httpx.post(
                endpoint,
                content=content,
                headers=self._headers(cfg.secret_key, {"Content-Type": mime_type, "x-upsert": "false"}),
                timeout=15.0,
            )
        except httpx.HTTPError as error:
            raise StorageUnavailable("No fue posible conectar con el almacenamiento de evidencias.") from error
        if res.status_code not in (200, 201):
            raise StorageUnavailable("No fue posible guardar la evidencia en el almacenamiento.")
        return cfg.bucket

    def download_object(self, bucket: str, object_path: str) -> bytes:
        cfg = self._config()
        target_bucket = bucket or cfg.bucket
        endpoint = f"{cfg.url}/storage/v1/object/{target_bucket}/{object_path}"
        try:
            res = httpx.get(endpoint, headers=self._headers(cfg.secret_key), timeout=15.0)
        except httpx.HTTPError as error:
            raise StorageUnavailable("No fue posible recuperar la evidencia.") from error
        if res.status_code != 200:
            raise StorageUnavailable("La evidencia no está disponible en el almacenamiento.")
        return res.content

    def delete_object(self, bucket: str, object_path: str) -> None:
        try:
            cfg = self._config()
            target_bucket = bucket or cfg.bucket
            endpoint = f"{cfg.url}/storage/v1/object/{target_bucket}/{object_path}"
            httpx.delete(endpoint, headers=self._headers(cfg.secret_key), timeout=10.0)
        except (StorageUnavailable, httpx.HTTPError):
            pass
