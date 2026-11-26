"""Select and reconcile completed four-image Flow ZIP batches locally."""
import hashlib
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

COUNT = 4
# shortcut: current Flow JPEGs only; widen format/dimensions if its export changes.
SIZE = (768, 1376)


def _aware(value: str) -> datetime:
    value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if value.utcoffset() is None:
        raise ValueError("timestamp must include a timezone")
    return value


def elapsed_seconds(start: str, end: str) -> float:
    return (_aware(end) - _aware(start)).total_seconds()


def new_archive(downloads: str | Path, started_at: str) -> Path | None:
    start = _aware(started_at).astimezone(timezone.utc)
    candidates = [path for path in Path(downloads).iterdir()
                  if path.is_file() and path.suffix.lower() == ".zip"
                  and datetime.fromtimestamp(path.stat().st_mtime, timezone.utc) >= start]
    if len(candidates) > 1:
        raise RuntimeError(f"ambiguous Flow ZIP download: {len(candidates)} new archives")
    return candidates[0] if candidates else None


def reconcile_archive(archive_path: str | Path, output_dir: str | Path) -> dict:
    """Verify a four-JPEG ZIP and add only missing v01-v04 files."""
    archive_path, output_dir = Path(archive_path), Path(output_dir)
    with ZipFile(archive_path) as archive:
        if bad_member := archive.testzip():
            raise ValueError(f"corrupt ZIP member: {bad_member}")
        images = [info for info in archive.infolist()
                  if not info.is_dir() and Path(info.filename).suffix.lower() in (".jpg", ".jpeg")]
        names = [info.filename for info in images]
        if len(set(names)) != len(names):
            raise ValueError("duplicate image member in Flow ZIP")
        if len(images) != COUNT:
            raise ValueError(f"expected {COUNT} JPEGs, found {len(images)}")

        batch = []
        for info in images:
            data = archive.read(info)
            with Image.open(BytesIO(data)) as image:
                image.load()
                if image.format != "JPEG" or image.mode != "RGB" or image.size != SIZE:
                    raise ValueError(f"invalid Flow image: {info.filename}")
            batch.append((info.filename, data))

    outputs = []
    for index, (member, data) in enumerate(batch, 1):
        destination = output_dir / f"v{index:02d}.jpg"
        status = "missing"
        if destination.exists():
            if destination.read_bytes() != data:
                raise FileExistsError(f"refusing to overwrite different candidate: {destination}")
            status = "preserved"
        outputs.append({"member": member, "path": destination, "data": data,
                        "sha256": hashlib.sha256(data).hexdigest(), "status": status})

    output_dir.mkdir(parents=True, exist_ok=True)
    for item in outputs:
        if item["status"] == "missing":
            with item["path"].open("xb") as target:
                target.write(item["data"])
            item["status"] = "extracted"

    files = [{"member": item["member"], "file": str(item["path"]),
              "bytes": len(item["data"]), "sha256": item["sha256"],
              "dimensions": SIZE, "format": "JPEG", "mode": "RGB",
              "status": item["status"]}
             for item in outputs]
    return {"archive": str(archive_path), "archive_bytes": archive_path.stat().st_size,
            "archive_sha256": hashlib.sha256(archive_path.read_bytes()).hexdigest(),
            "files": files,
            "extracted_count": sum(item["status"] == "extracted" for item in outputs),
            "preserved_count": sum(item["status"] == "preserved" for item in outputs)}
