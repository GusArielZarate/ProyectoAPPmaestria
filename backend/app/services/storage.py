"""Almacenamiento privado de documentos detrás de una interfaz.

- LocalStorage: guarda en un directorio del servidor que NO se publica como estático.
  Los archivos solo se descargan a través de la API, que valida permisos.
- S3Storage: punto de extensión para AWS S3 (bucket privado + URLs prefirmadas).
  No está habilitado todavía; se activará con STORAGE_BACKEND=s3.
"""
import hashlib
import os
import uuid
from abc import ABC, abstractmethod
from collections.abc import Iterator
from pathlib import Path

from ..config import get_settings


class StorageBackend(ABC):
    @abstractmethod
    def save(self, data: bytes, *, prefix: str, extension: str) -> str:
        """Guarda bytes y devuelve la clave interna (nunca una URL pública)."""

    @abstractmethod
    def open(self, key: str) -> Iterator[bytes]:
        """Devuelve el contenido del archivo en bloques."""

    @abstractmethod
    def delete(self, key: str) -> None: ...

    @staticmethod
    def build_key(prefix: str, extension: str) -> str:
        return f"{prefix.strip('/')}/{uuid.uuid4().hex}.{extension}"


class LocalStorage(StorageBackend):
    def __init__(self, root: str):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if not str(p).startswith(str(self.root) + os.sep):
            raise ValueError("Clave de archivo inválida")
        return p

    def save(self, data: bytes, *, prefix: str, extension: str) -> str:
        key = self.build_key(prefix, extension)
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        os.chmod(path, 0o600)
        return key

    def open(self, key: str) -> Iterator[bytes]:
        with self._path(key).open("rb") as fh:
            while chunk := fh.read(64 * 1024):
                yield chunk

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)


class S3Storage(StorageBackend):  # pragma: no cover - pendiente de habilitar
    """Implementación para AWS S3. Se habilitará cuando se indique.

    Plan: bucket privado con bloqueo de acceso público, cifrado SSE-S3/KMS, boto3
    put_object/get_object con la misma clave que genera build_key().
    """

    def __init__(self, bucket: str, region: str | None):
        raise NotImplementedError("El almacenamiento S3 aún no está habilitado (STORAGE_BACKEND=local)")

    def save(self, data: bytes, *, prefix: str, extension: str) -> str: ...
    def open(self, key: str) -> Iterator[bytes]: ...
    def delete(self, key: str) -> None: ...


_storage: StorageBackend | None = None


def get_storage() -> StorageBackend:
    global _storage
    if _storage is None:
        s = get_settings()
        if s.storage_backend == "s3":
            _storage = S3Storage(s.aws_s3_bucket or "", s.aws_region)
        else:
            _storage = LocalStorage(s.storage_local_path)
    return _storage


def sha256_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
