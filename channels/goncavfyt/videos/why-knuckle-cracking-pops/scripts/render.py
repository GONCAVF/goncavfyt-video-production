"""render.py — frames/approved/F0xx.png + voice + legendas -> render/final.mp4

Uso:
  python scripts/render.py                  # usa frames/approved (frames reais)
  python scripts/render.py --placeholder    # gera cards de teste em render/placeholder/
  python scripts/render.py --frames-dir <dir> --out <mp4>

Regras (do master prompt): hard-cut estatico (sem Ken Burns/pan/zoom), 1080x1920,
30 fps, H.264 + AAC, audio sincronizado (<=0.12s de diferenca), sem frames pretos.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, find_ffmpeg, find_ffprobe, load_config, read_json, rp, run, write_json  # noqa: E402

CREAM = (242, 232, 213)
CHARCOAL = (38, 34, 30)
FONT = "C:/Windows/Fonts/arialbd.ttf"


def make_placeholders(frames: list[dict], out_dir: Path, W: int, H: int) -> list[Path]:
    """Cards de teste (nao substituem as imagens do Flow) — validam o pipeline."""
    from PIL import Image, ImageDraw, ImageFont
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    f_id = ImageFont.truetype(FONT, 260)
    f_txt = ImageFont.truetype(FONT, 64)
    for f in frames:
        im = Image.new("RGB", (W, H), CREAM)
        d = ImageDraw.Draw(im)
        d.text((W // 2, H // 2 - 200), f["id"], font=f_id, fill=CHARCOAL, anchor="mm")
        words, line = f["span"].split(), ""
        lines = []
        for w in words:
            if len(line) + len(w) + 1 <= 26:
                line = (line + " " + w).strip()
            else:
                lines.append(line)
                line = w
        if line:
            lines.append(line)
        y = H // 2 + 140
        for ln in lines[:4]:
            d.text((W // 2, y), ln, font=f_txt, fill=CHARCOAL, anchor="mm")
            y += 90
        p = out_dir / f"{f['id']}.png"
        im.save(p)
        paths.append(p)
    return paths


def build_concat(paths: list[Path], timing: dict, out_list: Path) -> None:
    """Concat demuxer: um PNG por frame.

    Os cortes ficam nos `start` absolutos do manifest, para cada imagem entrar
    exactamente quando a sua microbeat comeca (F001 antecipa 0.237 s, o
    silencio inicial do audio).
    """
    by_id = {f["id"]: f for f in timing["frames"]}
    ids = [p.stem for p in paths]
    n = len(ids)
    durs = []
    for i, fid in enumerate(ids):
        f = by_id[fid]
        if i == 0:
            d = by_id[ids[1]]["start"] if n > 1 else f["end"]
        elif i < n - 1:
            d = by_id[ids[i + 1]]["start"] - f["start"]
        else:
            d = f["end"] - f["start"]
        durs.append(max(0.2, d))
    lines = []
    for p, d in zip(paths, durs):
        lines.append(f"file '{p.as_posix()}'")
        lines.append(f"duration {d:.3f}")
    # Repetir o ultimo ficheiro faz o demuxer aplicar a duracao do precedente.
    lines.append(f"file '{paths[-1].as_posix()}'")
    out_list.parent.mkdir(parents=True, exist_ok=True)
    out_list.write_text("\n".join(lines) + "\n", encoding="utf-8")


def check_images(paths: list[Path], W: int, H: int) -> list[str]:
    """Portrait legivel e formato uniforme para o concat nao reiniciar filtros."""
    from PIL import Image
    errs = []
    first_format = None
    for p in paths:
        try:
            with Image.open(p) as im:
                image_format = (im.size, im.mode)
                if first_format is None:
                    first_format = image_format
                elif image_format != first_format:
                    errs.append(f"{p.name}: dimensoes/modo diferentes; normalizar antes do concat")
                w, h = im.size
                if abs((w / h) - (W / H)) > 0.02:
                    errs.append(f"{p.name} {w}x{h} nao e 9:16")
                if w < 540 or h < 960:
                    errs.append(f"{p.name} {w}x{h} demasiado pequeno para 1080x1920")
        except Exception as e:
            errs.append(f"{p.name} ilegivel: {e}")
    return errs


def qa(mp4: Path, audio: Path, cfg: dict, report: Path) -> bool:
    fp = find_ffprobe()
    ok, log = run([fp, "-v", "error", "-show_entries",
                   "stream=codec_type,codec_name,width,height,r_frame_rate,channels:"
                   "format=duration",
                   "-of", "json", str(mp4)])
    ok2, alog = run([fp, "-v", "error", "-show_entries", "format=duration",
                     "-of", "default=nw=1:nk=1", str(audio)])
    try:
        info = json.loads(log)
        streams = info.get("streams", [])
        dur = float(info["format"]["duration"])
        adur = float(alog.strip().splitlines()[0])
    except Exception as e:
        report.write_text(f"QA FALHOU: nao consegui ler o mp4 ({e})\n", encoding="utf-8")
        return False

    v = next((s for s in streams if s.get("codec_type") == "video"), {})
    a = next((s for s in streams if s.get("codec_type") == "audio"), {})
    ff = find_ffmpeg()
    _, blog = run([ff, "-hide_banner", "-i", str(mp4), "-vf", "blackdetect=d=0.2:pix_th=0.10",
                   "-an", "-f", "null", "-"], timeout=900)
    blacks = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", blog)

    diff = abs(dur - adur)
    lines = [
        "# QA report",
        "",
        f"- ficheiro: {mp4}",
        f"- duracao video: {dur:.3f}s | audio: {adur:.3f}s | diff: {diff:.3f}s (limite 0.12)",
        f"- video: {v.get('codec_name')} {v.get('width')}x{v.get('height')} @ {v.get('r_frame_rate')}",
        f"- audio: {a.get('codec_name')} ({a.get('channels')}ch)",
        f"- frames pretos: {len(blacks)} {blacks[:5]}",
        f"- tamanho: {mp4.stat().st_size/1e6:.2f} MB",
        "",
        ("OK" if diff <= 0.12 and not blacks and v.get("width") == cfg["video"]["width"]
         and v.get("height") == cfg["video"]["height"] and a else "FALHA"),
    ]
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return lines[-1] == "OK"


def visual_gate_errors(root: Path, manifest_path: Path) -> list[str]:
    """Technical QA cannot grant user approval of channel identity/style."""
    from PIL import Image

    try:
        approval = json.loads((root / "logs/visual_approval.json").read_text(encoding="utf-8"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not all(isinstance(approval.get(k), str) and approval[k].strip()
                   for k in ("pilot_user_message", "final_user_message")):
            return ["Falta aprovacao visual explicita do utilizador (piloto e imagens finais)."]
        if approval.get("manifest_sha256") != hashlib.sha256(manifest_path.read_bytes()).hexdigest():
            return ["Aprovacao visual ausente ou desatualizada para este manifesto."]
        flow = approval.get("flow_collection", {})
        if flow.get("independent_project") is not True or not flow.get("url"):
            return ["Falta projeto Flow independente verificado."]
        evidence = (root / flow["evidence_file"]).resolve()
        if not evidence.is_relative_to(root.resolve()) or not evidence.is_file():
            return ["Falta evidencia local da pasta Flow."]
        frames = manifest["frames"]
        if not frames or frames[0].get("character_required") is not True or "dude" not in frames[0].get("refs", []):
            return ["Hook sem referencia canonica dude."]
        for frame in frames:
            if frame.get("character_required") and "dude" not in frame.get("refs", []):
                return [f"{frame['id']}: personagem sem referencia dude."]
            paths = [(root / p).resolve() for p in frame.get("variant_files", [])]
            if len(paths) != 4 or len(set(paths)) != 4:
                return [f"{frame['id']}: sao necessarios quatro candidatos independentes."]
            hashes = set()
            for path in paths:
                if not path.is_relative_to(root.resolve()):
                    return [f"{frame['id']}: candidato fora do workspace."]
                with Image.open(path) as image:
                    image.load()
                    if image.width >= image.height:
                        return [f"{frame['id']}: candidato nao e retrato."]
                hashes.add(hashlib.sha256(path.read_bytes()).hexdigest())
            if len(hashes) != 4:
                return [f"{frame['id']}: candidatos duplicados."]
        return []
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        return [f"Gate visual incompleto/invalido: {error}"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames-dir", default="", help="override da pasta das 33 imagens")
    ap.add_argument("--out", default="", help="override do mp4 final")
    ap.add_argument("--placeholder", action="store_true",
                    help="gera cards de teste e renderiza com eles (teste de pipeline)")
    args = ap.parse_args()

    cfg = load_config()
    if not args.placeholder:
        errors = visual_gate_errors(ROOT, rp(cfg, "manifest"))
        if errors:
            print("BLOQUEADO: " + " | ".join(errors))
            return 7
    timing = read_json(rp(cfg, "timing"))
    if not timing:
        print("Sem timing.json — corre primeiro: python scripts/voice_align.py")
        return 2
    audio = Path(timing["audio"])
    if not audio.exists():
        print(f"Audio em falta: {audio}")
        return 2

    frames_dir = Path(args.frames_dir) if args.frames_dir else rp(cfg, "frames_dir")
    out_mp4 = Path(args.out) if args.out else rp(cfg, "final_mp4")
    W, H, fps = cfg["video"]["width"], cfg["video"]["height"], cfg["video"]["fps"]

    if args.placeholder:
        frames_dir = ROOT / "render" / "placeholder"
        paths = make_placeholders(timing["frames"], frames_dir, W, H)
        print(f"  {len(paths)} placeholders em {frames_dir}")
        if not args.out:
            out_mp4 = ROOT / "render" / "preview_placeholder.mp4"
    else:
        paths = [frames_dir / f"{f['id']}.png" for f in timing["frames"]]
        missing = [p.name for p in paths if not p.exists()]
        if missing:
            print(f"FALTAM {len(missing)} frames: {', '.join(missing)}")
            print("(imagens do Flow ainda por gerar — ver README, secao 'Pipeline')")
            return 3

    errs = check_images(paths, W, H)
    if errs:
        print("Imagens invalidas:")
        for e in errs[:10]:
            print("  -", e)
        return 4

    lst = rp(cfg, "render_dir") / "frames.txt"
    build_concat(paths, timing, lst)
    ass_rel = (rp(cfg, "captions_ass").relative_to(ROOT)).as_posix()
    vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,"
          f"crop={W}:{H},"
          f"fps={fps},ass={ass_rel},format=yuv420p")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [find_ffmpeg(), "-y", "-hide_banner",
           "-f", "concat", "-safe", "0", "-i", lst.relative_to(ROOT).as_posix(),
           "-i", audio.relative_to(ROOT).as_posix(),
           "-vf", vf, "-r", str(fps),
           "-c:v", cfg["video"]["vcodec"], "-preset", cfg["video"]["preset"],
           "-crf", str(cfg["video"]["crf"]), "-pix_fmt", "yuv420p",
           "-c:a", cfg["video"]["acodec"], "-b:a", cfg["video"]["abitrate"],
            "-ar", "48000", "-ac", "2", "-shortest", "-t", str(float(timing["duration"])),
            "-movflags", "+faststart",
           out_mp4.relative_to(ROOT).as_posix()]
    (rp(cfg, "render_dir") / "render.cmd").write_text(
        " ".join(f'"{c}"' if " " in str(c) else str(c) for c in cmd) + "\n", encoding="utf-8")
    print("  a renderizar (ffmpeg, pode demorar 1-3 min)...")
    ok, log = run(cmd, cwd=ROOT, timeout=3600)
    if not ok:
        print("FFMPEG FALHOU:\n", log[-2500:])
        return 5
    print(f"OK -> {out_mp4}")
    return 0 if qa(out_mp4, audio, cfg, rp(cfg, "qa_report")) else 6


if __name__ == "__main__":
    raise SystemExit(main())
