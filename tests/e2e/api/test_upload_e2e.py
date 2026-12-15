"""E2E upload chain: HTTP multipart → RestView → S3 (MinIO) → presigned download.

Full-consistency verification of the upload path: a file is posted to the test
API view (`tests/api/views.py::Upload`), which stores it in the real MinIO via
`S3Engine.put_object` and returns a presigned URL; the test downloads the
object over HTTP and verifies content, ETag (MD5) and a SHA-256 checksum.

Both Django upload variants are exercised in order (FILE_UPLOAD_MAX_MEMORY_SIZE
= 512 in tests/settings.py; the threshold covers the whole multipart body):
1. small payload → InMemoryUploadedFile (variant 1, in memory)
2. large payload → TemporaryUploadedFile (variant 2, spilled to tmp)
"""

import contextlib
import hashlib

import boto3
import pytest
import requests
from botocore.exceptions import ClientError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

# FILE_UPLOAD_MAX_MEMORY_SIZE = 512 in tests/settings.py — the threshold
# applies to the whole multipart request body (file + overhead), see the
# MemoryFileUploadHandler.handle_raw_input note there.
IN_MEMORY_PAYLOAD = b"tiny" * 3  # 12 bytes → whole body ~250 B ≤ 512 → InMemoryUploadedFile
TEMP_PAYLOAD = b"bulk" * 512  # 2048 bytes → whole body ~2.3 KB > 512 → TemporaryUploadedFile


@pytest.fixture
def e2e_bucket():
    """Ensure 'test-bucket' exists (the view writes there per LAMB_S3_CONFIG).

    Unlike the root s3_bucket fixture, this one tolerates BucketAlreadyOwnedByYou
    and removes only the objects it may have created — the bucket itself is kept
    so parallel/sequential test modules sharing 'test-bucket' are not affected.
    """
    s3_client = boto3.client(
        "s3",
        endpoint_url="http://localhost:39000",
        aws_access_key_id="minio",
        aws_secret_access_key="minio123",
        region_name="us-east-1",
    )
    try:
        s3_client.create_bucket(Bucket="test-bucket")
    except ClientError as e:
        if e.response["Error"]["Code"] not in ("BucketAlreadyOwnedByYou", "BucketAlreadyExists"):
            pytest.skip(f"MinIO not available: {e}")

    yield "test-bucket"

    # remove only the e2e objects; keep the bucket for other test modules
    with contextlib.suppress(Exception):
        response = s3_client.list_objects_v2(Bucket="test-bucket", Prefix="e2e/")
        if "Contents" in response:
            objects = [{"Key": obj["Key"]} for obj in response["Contents"]]
            s3_client.delete_objects(Bucket="test-bucket", Delete={"Objects": objects})


def _upload_via_api(client: Client, name: str, payload: bytes) -> dict:
    """POST a multipart file to the upload view and decode the JSON response"""
    response = client.post("/upload/", {"file": SimpleUploadedFile(name, payload)}, format="multipart")
    assert response.status_code == 200
    return response.json()


def _verify_presigned_download(url: str, payload: bytes) -> None:
    """Download via the presigned URL and verify content + checksums"""
    downloaded = requests.get(url, timeout=10)
    assert downloaded.status_code == 200
    assert downloaded.content == payload
    # independent checksum verification (SHA-256 over both sides)
    assert hashlib.sha256(downloaded.content).hexdigest() == hashlib.sha256(payload).hexdigest()


@pytest.mark.e2e
class TestUploadE2E:
    """Full chain: HTTP → view → S3 → presigned download, both upload variants"""

    def test_01_small_upload_stays_in_memory(self, e2e_bucket):
        """Variant 1: payload under FILE_UPLOAD_MAX_MEMORY_SIZE → InMemoryUploadedFile"""
        client = Client()
        data = _upload_via_api(client, "small.txt", IN_MEMORY_PAYLOAD)

        assert data["upload_class"] == "InMemoryUploadedFile"
        assert data["size"] == len(IN_MEMORY_PAYLOAD)
        assert data["path"] == "e2e/small.txt"
        # S3 ETag for a single-part upload is the MD5 hexdigest (quotes stripped by put_object)
        assert data["etag"] == hashlib.md5(IN_MEMORY_PAYLOAD).hexdigest()
        _verify_presigned_download(data["url"], IN_MEMORY_PAYLOAD)

    def test_02_large_upload_spills_to_temp_file(self, e2e_bucket):
        """Variant 2: payload above FILE_UPLOAD_MAX_MEMORY_SIZE → TemporaryUploadedFile"""
        client = Client()
        data = _upload_via_api(client, "large.bin", TEMP_PAYLOAD)

        assert data["upload_class"] == "TemporaryUploadedFile"
        assert data["size"] == len(TEMP_PAYLOAD)
        assert data["path"] == "e2e/large.bin"
        assert data["etag"] == hashlib.md5(TEMP_PAYLOAD).hexdigest()
        _verify_presigned_download(data["url"], TEMP_PAYLOAD)
