"""common.py — config, caminhos e ffmpeg do projecto GONCAVFYT.
Nada aqui depende dos outros canais (CameraWatch / Reddit Stories).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]      # .../ytVideos/channels/goncavfyt
WS = ROOT.parents[1]                            # .../ytVideos


def load_config(path: str | Path | None = None) -> dict:
    p = Path(path) if path else ROOT / "config.yaml"
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def rp(cfg: dict, key: str) -> Path:
    """Caminho absoluto de paths.<key> (relativo ao projecto)."""
    return (ROOT / cfg["paths"][key]).resolve()


def find_ffmpeg() -> str:
    for c in (shutil.which("ffmpeg"),
              str(WS / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe"),
              str(WS / "tools" / "ffmpeg.exe")):
        if c and Path(c).exists():
            return c
    raise RuntimeError("ffmpeg nao encontrado (PATH, tools/ffmpeg/bin, tools/ffmpeg)")


def find_ffprobe() -> str:
    for c in (shutil.which("ffprobe"),
              str(WS / "tools" / "ffmpeg" / "bin" / "ffprobe.exe"),
              str(WS / "tools" / "ffprobe.exe")):
        if c and Path(c).exists():
            return c
    raise RuntimeError("ffprobe nao encontrado")


def run(cmd: list[str], cwd: Path | None = None, timeout: int = 3600) -> tuple[bool, str]:
    p = subprocess.run([str(c) for c in cmd], cwd=str(cwd) if cwd else None,
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout)
    return p.returncode == 0, (p.stdout or "") + (p.stderr or "")


def write_json(path: Path, data) -> None:
    """Escrita atomica (tmp + replace) — state.json nunca fica a meio."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def read_json(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))
