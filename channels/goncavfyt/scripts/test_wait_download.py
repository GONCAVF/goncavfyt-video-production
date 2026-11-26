import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path


HELPER = Path(__file__).with_name("wait_download.ps1")


class WaitDownload(unittest.TestCase):
    def test_late_helper_selects_one_archive_since_aware_start_without_overwrite(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            downloads = root / "Downloads"
            downloads.mkdir()
            started_at = datetime.now(timezone.utc) - timedelta(seconds=10)
            payload = b"completed archive"
            archive = downloads / "transfer already arrived.zip"
            archive.write_bytes(payload)
            archive_time = started_at.timestamp() + 2
            os.utime(archive, (archive_time, archive_time))
            destination = root / "inbox" / "batch.zip"

            result = subprocess.run(
                [
                    "powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                    "-File", str(HELPER), "-Destination", str(destination),
                    "-DownloadsDir", str(downloads), "-StartedAt", started_at.isoformat(),
                    "-TimeoutSec", "1",
                ],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout)["sha256"].lower(), hashlib.sha256(payload).hexdigest())
            self.assertEqual(destination.read_bytes(), payload)
            self.assertFalse(archive.exists())

    def test_ambiguous_qualifying_archives_fail_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            downloads = root / "Downloads"
            downloads.mkdir()
            started_at = datetime.now(timezone.utc) - timedelta(seconds=10)
            for name in ("transfer one.zip", "transfer two.zip"):
                archive = downloads / name
                archive.write_bytes(name.encode())
                timestamp = started_at.timestamp() + 2
                os.utime(archive, (timestamp, timestamp))
            destination = root / "inbox" / "batch.zip"

            result = subprocess.run(
                [
                    "powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                    "-File", str(HELPER), "-Destination", str(destination),
                    "-DownloadsDir", str(downloads), "-StartedAt", started_at.isoformat(),
                    "-TimeoutSec", "1",
                ],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )

            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn("ambiguous", (result.stdout + result.stderr).lower())
            self.assertFalse(destination.exists())
            self.assertEqual({path.name: path.read_bytes() for path in downloads.iterdir()},
                             {"transfer one.zip": b"transfer one.zip",
                              "transfer two.zip": b"transfer two.zip"})

    def test_timezone_naive_started_at_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            downloads = root / "Downloads"
            downloads.mkdir()
            destination = root / "inbox" / "batch.zip"

            result = subprocess.run(
                [
                    "powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                    "-File", str(HELPER), "-Destination", str(destination),
                    "-DownloadsDir", str(downloads), "-StartedAt", "2026-11-16T12:00:00",
                    "-TimeoutSec", "1",
                ],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("timezone", (result.stdout + result.stderr).lower())
            self.assertFalse(destination.exists())

    def test_existing_destination_is_preserved_and_source_zip_remains(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            downloads = root / "Downloads"
            downloads.mkdir()
            started_at = datetime.now(timezone.utc) - timedelta(seconds=10)
            source = downloads / "transfer already arrived.zip"
            source.write_bytes(b"source archive")
            timestamp = started_at.timestamp() + 2
            os.utime(source, (timestamp, timestamp))
            destination = root / "inbox" / "batch.zip"
            destination.parent.mkdir()
            original = b"existing destination"
            destination.write_bytes(original)

            result = subprocess.run(
                [
                    "powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                    "-File", str(HELPER), "-Destination", str(destination),
                    "-DownloadsDir", str(downloads), "-StartedAt", started_at.isoformat(),
                    "-TimeoutSec", "1",
                ],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("already exists", (result.stdout + result.stderr).lower())
            self.assertEqual(destination.read_bytes(), original)
            self.assertEqual({path.name: path.read_bytes() for path in downloads.iterdir()},
                             {source.name: b"source archive"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
