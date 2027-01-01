from __future__ import annotations

import json
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .exporter import create_anonymized_archive
from .models import RunSummary
from .uploader import UploadError, post_archive


@dataclass(frozen=True)
class PreparedSubmission:
    archive_path: Path
    submission_id: str


@dataclass(frozen=True)
class UploadResult:
    archive_path: Path
    submission_id: str
    duplicate: bool
    response: dict[str, Any]


def is_upload_configured(config: Any) -> bool:
    return bool(getattr(config, "upload_url", None) and getattr(config, "upload_public_key", None))


def prepare_submission(summary: RunSummary, config: Any, store: Any) -> PreparedSubmission:
    """Create the allowlisted local archive once for GUI, CLI and Termux."""
    export_dir = config.anonymized_export_dir or config.data_dir / "exports"
    archive = create_anonymized_archive(summary, export_dir)
    try:
        with zipfile.ZipFile(archive) as zip_file:
            payload = json.loads(zip_file.read("benchmark_submission.json"))
    except (OSError, zipfile.BadZipFile, KeyError, json.JSONDecodeError) as exc:
        raise UploadError(f"Could not verify the anonymized submission archive: {exc}") from exc
    submission_id = str(payload.get("submission_id") or "")
    if not submission_id:
        raise UploadError("The anonymized archive does not contain a submission ID.")
    store.record_export(archive.name, submission_id)
    return PreparedSubmission(archive_path=archive, submission_id=submission_id)


def send_submission(prepared: PreparedSubmission, config: Any, store: Any) -> UploadResult:
    """The one shared upload implementation used by GUI and every console launcher."""
    if not is_upload_configured(config):
        raise UploadError("Upload is not configured. Set VIAI_UPLOAD_URL and VIAI_UPLOAD_PUBLIC_KEY in the local .env file.")
    try:
        response = post_archive(
            prepared.archive_path,
            upload_url=config.upload_url,
            public_key_b64=config.upload_public_key,
        )
    except UploadError as exc:
        store.record_submission(prepared.archive_path.name, config.upload_url, "FAILED", str(exc)[:500])
        raise

    submission_id = str(response.get("submission_id") or prepared.submission_id)
    store.record_submission(
        prepared.archive_path.name,
        config.upload_url,
        "ACCEPTED",
        f"submission_id={submission_id}; duplicate={bool(response.get('duplicate'))}",
    )
    return UploadResult(
        archive_path=prepared.archive_path,
        submission_id=submission_id,
        duplicate=bool(response.get("duplicate")),
        response=response,
    )
