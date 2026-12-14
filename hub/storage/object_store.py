"""Create and read immutable objects through explicit, injected providers."""

import hashlib
import json
import re
from contextlib import closing
from typing import Protocol

KEY_SEGMENT = re.compile(r"[a-z0-9._-]+")


def _object_key(key: str) -> str:
    if any(
        part in {".", ".."} or not KEY_SEGMENT.fullmatch(part)
        for part in key.split("/")
    ):
        raise ValueError("Invalid storage object key")
    return key


class ObjectStore(Protocol):
    """Keys are relative slash-separated paths with lowercase ASCII segments."""

    def put_new(self, key: str, data: bytes) -> str:
        """Create an object without overwriting it and return an opaque receipt."""
        ...

    def read(self, key: str) -> bytes:
        """Read the complete contents of an object by its key."""
        ...


def verify_object(store: ObjectStore, key: str, expected: bytes) -> None:
    expected_hash = hashlib.sha256(expected).digest()
    if hashlib.sha256(store.read(key)).digest() != expected_hash:
        raise RuntimeError("Probe content mismatch")


class DropboxObjectStore:
    """Use the existing Dropbox client and its create-only upload behavior."""

    def __init__(self, client):
        self.client = client

    def put_new(self, key: str, data: bytes) -> str:
        result = self.client.content("files/upload", "/" + _object_key(key), data)
        return json.loads(result)["id"]

    def read(self, key: str) -> bytes:
        return self.client.content("files/download", "/" + _object_key(key))


class ExperimentalR2ObjectStore:
    """Use an injected S3-compatible client for the private R2 experiment."""

    prefix = "experiments/observatorio-im/"

    def __init__(self, client, bucket: str):
        if not bucket.strip():
            raise ValueError("An experimental R2 bucket is required")
        self.client = client
        self.bucket = bucket

    def put_new(self, key: str, data: bytes) -> str:
        result = self.client.put_object(
            Bucket=self.bucket,
            Key=self.prefix + _object_key(key),
            Body=data,
            IfNoneMatch="*",
        )
        return result["ETag"]

    def read(self, key: str) -> bytes:
        response = self.client.get_object(
            Bucket=self.bucket,
            Key=self.prefix + _object_key(key),
        )
        with closing(response["Body"]) as body:
            return body.read()
