import hashlib
from pathlib import Path
import boto3
from botocore.exceptions import BotoCoreError, ClientError
from flask import current_app


class PrivateInvoiceStorage:
    """Abstraction for durable private invoice PDF storage (S3-compatible or dev local private)."""

    def put_bytes(self, object_key: str, content: bytes, content_type: str = "application/pdf") -> dict:
        raise NotImplementedError

    def get_bytes(self, object_key: str) -> bytes:
        raise NotImplementedError

    def create_signed_download_url(self, object_key: str, filename: str, expires_in: int = 300) -> str | None:
        return None


class LocalPrivateStorage(PrivateInvoiceStorage):
    def __init__(self, base_dir: str):
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, object_key: str) -> Path:
        clean_key = object_key.lstrip("/\\")
        target = (self.base_dir / clean_key).resolve()
        if self.base_dir not in target.parents and target != self.base_dir:
            raise ValueError("Invalid object key path.")
        return target

    def put_bytes(self, object_key: str, content: bytes, content_type: str = "application/pdf") -> dict:
        path = self._safe_path(object_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        checksum = hashlib.sha256(content).hexdigest()
        return {
            "storage_backend": "local_private",
            "object_key": object_key,
            "file_size_bytes": len(content),
            "sha256_checksum": checksum,
        }

    def get_bytes(self, object_key: str) -> bytes:
        path = self._safe_path(object_key)
        if not path.is_file():
            raise FileNotFoundError(f"Invoice file '{object_key}' not found in local private storage.")
        return path.read_bytes()


class S3PrivateStorage(PrivateInvoiceStorage):
    def __init__(
        self,
        *,
        bucket: str,
        access_key: str,
        secret_key: str,
        endpoint_url: str | None = None,
        region_name: str = "auto",
    ):
        self.bucket = bucket
        kwargs = {
            "aws_access_key_id": access_key,
            "aws_secret_access_key": secret_key,
            "region_name": region_name or "auto",
        }
        if endpoint_url:
            kwargs["endpoint_url"] = endpoint_url
        self.client = boto3.client("s3", **kwargs)

    def put_bytes(self, object_key: str, content: bytes, content_type: str = "application/pdf") -> dict:
        try:
            self.client.put_object(
                Bucket=self.bucket,
                Key=object_key,
                Body=content,
                ContentType=content_type,
                ACL="private",
            )
        except (BotoCoreError, ClientError) as exc:
            raise RuntimeError(f"Failed to upload invoice to object storage: {exc}") from exc

        checksum = hashlib.sha256(content).hexdigest()
        return {
            "storage_backend": "s3",
            "object_key": object_key,
            "file_size_bytes": len(content),
            "sha256_checksum": checksum,
        }

    def get_bytes(self, object_key: str) -> bytes:
        try:
            resp = self.client.get_object(Bucket=self.bucket, Key=object_key)
            return resp["Body"].read()
        except (BotoCoreError, ClientError) as exc:
            raise FileNotFoundError(f"Failed to retrieve invoice from object storage: {exc}") from exc

    def create_signed_download_url(self, object_key: str, filename: str, expires_in: int = 300) -> str | None:
        try:
            return self.client.generate_presigned_url(
                "get_object",
                Params={
                    "Bucket": self.bucket,
                    "Key": object_key,
                    "ResponseContentDisposition": f'attachment; filename="{filename}"',
                    "ResponseContentType": "application/pdf",
                },
                ExpiresIn=expires_in,
            )
        except (BotoCoreError, ClientError):
            return None


def get_invoice_storage() -> PrivateInvoiceStorage:
    backend = current_app.config.get("STORAGE_BACKEND", "local_private").lower()
    if backend == "s3":
        bucket = current_app.config.get("STORAGE_BUCKET")
        access_key = current_app.config.get("STORAGE_ACCESS_KEY")
        secret_key = current_app.config.get("STORAGE_SECRET_KEY")
        if not (bucket and access_key and secret_key):
            raise RuntimeError("S3 storage is selected but STORAGE_BUCKET/ACCESS_KEY/SECRET_KEY are missing.")
        return S3PrivateStorage(
            bucket=bucket,
            access_key=access_key,
            secret_key=secret_key,
            endpoint_url=current_app.config.get("STORAGE_ENDPOINT") or None,
            region_name=current_app.config.get("STORAGE_REGION", "auto"),
        )
    return LocalPrivateStorage(current_app.config.get("LOCAL_PRIVATE_STORAGE_DIR", "./private_storage"))
