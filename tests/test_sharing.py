import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from vitalbench.sharing import prepare_submission, send_submission, is_upload_configured


class FakeStore:
    def __init__(self):
        self.exports = []
        self.submissions = []
    def record_export(self, *args): self.exports.append(args)
    def record_submission(self, *args): self.submissions.append(args)


class SharingTests(unittest.TestCase):
    def test_prepare_and_send_share_the_same_submission_path(self):
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / "payload.zip"
            archive.write_bytes(b"placeholder")
            config = SimpleNamespace(upload_url="https://example.com/viai/api/upload.php", upload_public_key="pub", anonymized_export_dir=Path(temp), data_dir=Path(temp))
            store = FakeStore()
            fake_summary = object()
            def create_archive(_summary, _folder):
                import zipfile, json
                with zipfile.ZipFile(archive, "w") as zf:
                    zf.writestr("benchmark_submission.json", json.dumps({"submission_id":"123e4567-e89b-42d3-a456-426614174000"}))
                return archive
            with patch("vitalbench.sharing.create_anonymized_archive", side_effect=create_archive):
                prepared = prepare_submission(fake_summary, config, store)
            self.assertTrue(is_upload_configured(config))
            self.assertEqual(len(store.exports), 1)
            with patch("vitalbench.sharing.post_archive", return_value={"ok":True,"submission_id":prepared.submission_id,"duplicate":False}) as upload:
                result = send_submission(prepared, config, store)
            upload.assert_called_once_with(archive, upload_url=config.upload_url, public_key_b64="pub")
            self.assertEqual(result.submission_id, prepared.submission_id)
            self.assertEqual(store.submissions[0][2], "ACCEPTED")

    def test_unconfigured_submission_stays_local_and_never_calls_uploader(self):
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / "payload.zip"
            archive.write_bytes(b"placeholder")
            config = SimpleNamespace(upload_url="https://example.com/viai/api/upload.php", upload_public_key=None, anonymized_export_dir=Path(temp), data_dir=Path(temp))
            store = FakeStore()
            def create_archive(_summary, _folder):
                import zipfile, json
                with zipfile.ZipFile(archive, "w") as zf:
                    zf.writestr("benchmark_submission.json", json.dumps({"submission_id":"123e4567-e89b-42d3-a456-426614174000"}))
                return archive
            with patch("vitalbench.sharing.create_anonymized_archive", side_effect=create_archive):
                prepared = prepare_submission(object(), config, store)
            self.assertTrue(prepared.archive_path.is_file())
            self.assertFalse(is_upload_configured(config))
            with patch("vitalbench.sharing.post_archive") as upload:
                from vitalbench.uploader import UploadError
                with self.assertRaises(UploadError):
                    send_submission(prepared, config, store)
            upload.assert_not_called()
            self.assertEqual(len(store.exports), 1)


if __name__ == "__main__":
    unittest.main()
