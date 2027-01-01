import base64
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vitalbench.uploader import UploadError, create_upload_envelope, post_archive


class _FakeResponse:
    def __init__(self, body: bytes, status: int = 201):
        self._body = body
        self.status = status
    def __enter__(self):
        return self
    def __exit__(self, *_args):
        return False
    def read(self, _limit=-1):
        return self._body


class UploaderTests(unittest.TestCase):
    def _fake_nacl(self):
        nacl_module = types.ModuleType("nacl")
        public_module = types.ModuleType("nacl.public")
        class PublicKey(bytes):
            pass
        class SealedBox:
            def __init__(self, _public_key):
                pass
            def encrypt(self, plaintext: bytes) -> bytes:
                return b"sealed-test-prefix" + plaintext
        public_module.PublicKey = PublicKey
        public_module.SealedBox = SealedBox
        nacl_module.public = public_module
        return {"nacl": nacl_module, "nacl.public": public_module}

    def test_envelope_contains_only_version_and_sealed_ciphertext(self):
        public_key = base64.b64encode(b"P" * 32).decode()
        with tempfile.TemporaryDirectory() as temp_dir:
            archive = Path(temp_dir) / "test.zip"
            archive.write_bytes(b"zip-payload")
            with patch.dict(sys.modules, self._fake_nacl()):
                body = create_upload_envelope(archive, public_key)
        envelope = json.loads(body)
        self.assertEqual(set(envelope), {"version", "ciphertext"})
        self.assertEqual(envelope["version"], 1)
        self.assertTrue(base64.b64decode(envelope["ciphertext"]).endswith(b"zip-payload"))

    def test_rejects_missing_or_invalid_public_key(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            archive = Path(temp_dir) / "test.zip"
            archive.write_bytes(b"zip-payload")
            with self.assertRaises(UploadError):
                create_upload_envelope(archive, "")
            with patch.dict(sys.modules, self._fake_nacl()):
                with self.assertRaises(UploadError):
                    create_upload_envelope(archive, base64.b64encode(b"short").decode())

    def test_rejects_non_https_remote_url(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            archive = Path(temp_dir) / "test.zip"
            archive.write_bytes(b"zip-payload")
            with self.assertRaises(UploadError):
                post_archive(archive, upload_url="http://example.com/viai/api/upload.php", public_key_b64="")

    def test_localhost_http_is_allowed_for_development(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            archive = Path(temp_dir) / "test.zip"
            archive.write_bytes(b"zip-payload")
            fake_response = _FakeResponse(b'{"ok":true,"submission_id":"abc"}')
            with patch.dict(sys.modules, self._fake_nacl()):
                with patch("vitalbench.uploader.urllib.request.urlopen", return_value=fake_response) as opened:
                    result = post_archive(
                        archive, upload_url="http://127.0.0.1:8000/viai/api/upload.php",
                        public_key_b64=base64.b64encode(b"P" * 32).decode(), max_attempts=1,
                    )
            self.assertTrue(result["ok"])
            request = opened.call_args.args[0]
            self.assertNotIn("X-VIAI-Key-Id", request.headers)
            self.assertNotIn("X-VIAI-Signature", request.headers)

    def test_retries_temporary_http_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            archive = Path(temp_dir) / "test.zip"
            archive.write_bytes(b"zip-payload")
            public_key = base64.b64encode(b"P" * 32).decode()
            temporary = HTTPError("https://example.com", 503, "temporary", {}, None)
            calls = [temporary, _FakeResponse(b'{"ok":true,"submission_id":"abc"}')]
            def fake_open(*_args, **_kwargs):
                current = calls.pop(0)
                if isinstance(current, Exception):
                    raise current
                return current
            with patch.dict(sys.modules, self._fake_nacl()):
                with patch("vitalbench.uploader.urllib.request.urlopen", side_effect=fake_open):
                    with patch("vitalbench.uploader.time.sleep"):
                        result = post_archive(archive, upload_url="https://example.com/viai/api/upload.php", public_key_b64=public_key, max_attempts=2)
            self.assertEqual(result["submission_id"], "abc")

    def test_rejected_response_is_not_reported_as_success(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            archive = Path(temp_dir) / "test.zip"
            archive.write_bytes(b"zip-payload")
            fake_response = _FakeResponse(b'{"ok":false,"error":"invalid archive"}', 400)
            with patch.dict(sys.modules, self._fake_nacl()):
                with patch("vitalbench.uploader.urllib.request.urlopen", return_value=fake_response):
                    with self.assertRaisesRegex(UploadError, "invalid archive"):
                        post_archive(archive, upload_url="https://example.com/viai/api/upload.php", public_key_b64=base64.b64encode(b"P" * 32).decode(), max_attempts=1)


if __name__ == "__main__":
    unittest.main()
