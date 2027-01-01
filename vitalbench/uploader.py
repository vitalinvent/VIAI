from __future__ import annotations

import base64
import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


MAX_ARCHIVE_BYTES = 12 * 1024 * 1024
RETRYABLE_HTTP_CODES = {408, 425, 429, 500, 502, 503, 504}


class UploadError(RuntimeError):
    """A safe, user-displayable upload error."""


def encrypt_archive(archive_path: Path, public_key_b64: str) -> bytes:
    """Encrypt a ZIP with libsodium sealed boxes; only the server has the private key."""
    if not public_key_b64 or not public_key_b64.strip():
        raise UploadError("VIAI_UPLOAD_PUBLIC_KEY is not configured.")
    try:
        from nacl.public import PublicKey, SealedBox
    except ImportError as exc:
        raise UploadError(
            "Upload encryption needs PyNaCl. Install it with: "
            "python -m pip install -r requirements-upload.txt"
        ) from exc

    try:
        public_key = base64.b64decode(public_key_b64.strip(), validate=True)
    except Exception as exc:
        raise UploadError("VIAI_UPLOAD_PUBLIC_KEY is not valid Base64.") from exc
    if len(public_key) != 32:
        raise UploadError("VIAI_UPLOAD_PUBLIC_KEY must decode to exactly 32 bytes.")

    try:
        archive_bytes = archive_path.read_bytes()
    except OSError as exc:
        raise UploadError(f"Could not read anonymized archive: {exc}") from exc
    if not archive_bytes or len(archive_bytes) > MAX_ARCHIVE_BYTES:
        raise UploadError("Anonymized ZIP is empty or exceeds the server's 12 MiB archive limit.")

    try:
        return SealedBox(PublicKey(public_key)).encrypt(archive_bytes)
    except Exception as exc:
        raise UploadError(f"Could not encrypt submission archive: {type(exc).__name__}: {exc}") from exc


def create_upload_envelope(archive_path: Path, public_key_b64: str) -> bytes:
    """Create the tokenless envelope. The client contains no shared or private secret."""
    ciphertext = encrypt_archive(archive_path, public_key_b64)
    return json.dumps(
        {"version": 1, "ciphertext": base64.b64encode(ciphertext).decode("ascii")},
        separators=(",", ":"),
    ).encode("utf-8")


def post_archive(
    archive_path: Path,
    *,
    upload_url: str,
    public_key_b64: str,
    timeout_s: float = 45.0,
    max_attempts: int = 3,
) -> dict[str, Any]:
    """POST the sealed archive over HTTPS, retrying only transient failures."""
    parsed = urlparse((upload_url or "").strip())
    local_http = parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
    if parsed.scheme != "https" and not local_http:
        raise UploadError("VIAI_UPLOAD_URL must use HTTPS. HTTP is allowed only for localhost testing.")
    if parsed.scheme not in {"https", "http"} or not parsed.netloc:
        raise UploadError("VIAI_UPLOAD_URL is not a valid HTTP(S) URL.")
    if max_attempts < 1 or max_attempts > 5:
        raise UploadError("max_attempts must be between 1 and 5.")

    body = create_upload_envelope(archive_path, public_key_b64)
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "VIAI-Benchmark/0.5.1",
    }
    delays = (1.0, 3.0, 7.0, 10.0)

    for attempt in range(max_attempts):
        request = urllib.request.Request(upload_url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=timeout_s) as response:
                raw = response.read(64 * 1024)
                status = int(response.status)
        except urllib.error.HTTPError as exc:
            detail = exc.read(4096).decode("utf-8", errors="replace")
            if exc.code in RETRYABLE_HTTP_CODES and attempt + 1 < max_attempts:
                time.sleep(delays[min(attempt, len(delays) - 1)])
                continue
            raise UploadError(f"HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if attempt + 1 < max_attempts:
                time.sleep(delays[min(attempt, len(delays) - 1)])
                continue
            reason = getattr(exc, "reason", exc)
            raise UploadError(f"Could not reach VIAI server after {max_attempts} attempts: {reason}") from exc

        try:
            result = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise UploadError(f"VIAI server returned invalid JSON (HTTP {status}).") from exc
        if not isinstance(result, dict):
            raise UploadError(f"VIAI server returned an unexpected response (HTTP {status}).")
        if status < 200 or status >= 300 or not result.get("ok"):
            message = str(result.get("error") or f"Server rejected the upload (HTTP {status}).")
            if status in RETRYABLE_HTTP_CODES and attempt + 1 < max_attempts:
                time.sleep(delays[min(attempt, len(delays) - 1)])
                continue
            raise UploadError(message)
        return result

    raise UploadError("Upload failed after retrying temporary server/network errors.")
