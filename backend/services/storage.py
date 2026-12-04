"""Cloud storage for uploaded images and songs (AWS S3).

The IAM key can only write under the rag-demo/ prefix and cannot list or delete, so:
  * every object goes to rag-demo/<S3_FOLDER>/<random id><ext>
  * no ACL is passed and ContentType is always set
  * files are public to read: https://<bucket>.s3.<region>.amazonaws.com/<key>
If S3 is not configured, callers fall back to the local images/ and audio/ folders.
"""
import mimetypes
import os
import uuid

_s3 = None


def enabled() -> bool:
    return all(os.getenv(k) for k in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "S3_BUCKET", "S3_REGION"))


def _client():
    global _s3
    if _s3 is None:
        import boto3
        from botocore.config import Config

        _s3 = boto3.client(
            "s3",
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
            region_name=os.getenv("S3_REGION"),
            config=Config(retries={"max_attempts": 3, "mode": "standard"}),
        )
    return _s3


def public_url(key: str) -> str:
    return f"https://{os.getenv('S3_BUCKET')}.s3.{os.getenv('S3_REGION')}.amazonaws.com/{key}"


def upload(data: bytes, filename: str, content_type: str | None = None) -> str:
    """Store bytes in S3 and return the public URL."""
    ext = os.path.splitext(filename)[1].lower()
    content_type = content_type or mimetypes.guess_type(filename)[0] or "application/octet-stream"
    folder = (os.getenv("S3_FOLDER") or "media").strip("/")
    key = f"rag-demo/{folder}/{uuid.uuid4().hex}{ext}"
    _client().put_object(Bucket=os.getenv("S3_BUCKET"), Key=key, Body=data, ContentType=content_type)
    return public_url(key)
