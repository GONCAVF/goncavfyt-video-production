"""Offline checks for local Flow ZIP reconciliation; no browser or network."""
import hashlib
import io
import os
import sys
import tempfile
import unittest
import warnings
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flow_batch as B


def jpeg_bytes(color):
    data = io.BytesIO()
    Image.new("RGB", (768, 1376), color).save(data, format="JPEG")
    return data.getvalue()


class FlowBatch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.downloads = self.root / "transferências"
        self.downloads.mkdir()
        self.started_at = datetime(2026, 10, 24, 20, 0, tzinfo=timezone(timedelta(hours=1)))

    def make_zip(self, path, *, duplicate_member=False):
        payloads = [jpeg_bytes((i * 40, 10, 30)) for i in range(1, 5)]
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            for index, data in enumerate(payloads, 1):
                name = f"Man_moving_márbles_{index}.jpg"
                archive.writestr(name, data)
                if duplicate_member and index == 1:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore", UserWarning)
                        archive.writestr(name, data)
        return payloads

    def set_archive_time(self, path, when):
        os.utime(path, (when.timestamp(), when.timestamp()))

    def test_selects_one_new_zip_at_an_accented_path_using_aware_time(self):
        archive = self.downloads / "transferência (é).zip"
        self.make_zip(archive)
        self.set_archive_time(archive, self.started_at + timedelta(seconds=2))
        self.assertEqual(B.new_archive(self.downloads, self.started_at.isoformat()), archive)

    def test_duplicate_new_archives_are_ambiguous(self):
        archives = [self.downloads / name for name in ("batch.zip", "transferência.zip")]
        for archive in archives:
            self.make_zip(archive)
            self.set_archive_time(archive, self.started_at + timedelta(seconds=2))
        with self.assertRaisesRegex(RuntimeError, "ambiguous"):
            B.new_archive(self.downloads, self.started_at.isoformat())

    def test_no_new_archive_returns_none_and_naive_timestamps_are_rejected(self):
        self.assertIsNone(B.new_archive(self.downloads, self.started_at.isoformat()))
        with self.assertRaisesRegex(ValueError, "timezone"):
            B.new_archive(self.downloads, "2026-10-24T20:00:00")

    def test_elapsed_seconds_uses_timezone_offsets(self):
        self.assertEqual(B.elapsed_seconds("2026-10-24T20:00:00+01:00",
                                           "2026-10-24T19:15:00Z"), 900)
        with self.assertRaisesRegex(ValueError, "timezone"):
            B.elapsed_seconds("2026-10-24T20:00:00", "2026-10-24T20:15:00Z")

    def test_reconciles_only_missing_images_under_unicode_workspace_path(self):
        archive = self.downloads / "manos_húmedas.zip"
        payloads = self.make_zip(archive)
        output = self.root / "fotos" / "candidatos" / "mãos molhadas" / "F004"
        output.mkdir(parents=True)
        (output / "v01.jpg").write_bytes(payloads[0])
        existing_mtime = (output / "v01.jpg").stat().st_mtime_ns

        result = B.reconcile_archive(archive, output)

        self.assertEqual(result["extracted_count"], 3)
        self.assertEqual(result["preserved_count"], 1)
        self.assertEqual((output / "v01.jpg").read_bytes(), payloads[0])
        self.assertEqual((output / "v01.jpg").stat().st_mtime_ns, existing_mtime)
        self.assertEqual([(output / f"v{i:02d}.jpg").read_bytes() for i in range(1, 5)], payloads)
        self.assertEqual([file["sha256"] for file in result["files"]],
                         [hashlib.sha256(data).hexdigest() for data in payloads])

    def test_existing_files_are_preserved_and_conflicts_are_not_overwritten(self):
        archive = self.downloads / "batch.zip"
        payloads = self.make_zip(archive)
        already_saved = self.root / "already-saved"
        already_saved.mkdir()
        for i, data in enumerate(payloads, 1):
            (already_saved / f"v{i:02d}.jpg").write_bytes(data)
        before = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in already_saved.iterdir()}
        result = B.reconcile_archive(archive, already_saved)
        self.assertEqual(result["extracted_count"], 0)
        self.assertEqual(result["preserved_count"], 4)
        self.assertEqual({p.name: (p.read_bytes(), p.stat().st_mtime_ns)
                          for p in already_saved.iterdir()}, before)

        conflict = self.root / "conflict"
        conflict.mkdir()
        original = jpeg_bytes((200, 1, 2))
        (conflict / "v01.jpg").write_bytes(original)
        with self.assertRaises(FileExistsError):
            B.reconcile_archive(archive, conflict)
        self.assertEqual((conflict / "v01.jpg").read_bytes(), original)

    def test_rejects_duplicate_zip_members(self):
        archive = self.downloads / "duplicate-members.zip"
        self.make_zip(archive, duplicate_member=True)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            B.reconcile_archive(archive, self.root / "output")


if __name__ == "__main__":
    unittest.main(verbosity=2)
