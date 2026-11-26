"""voice_align.py — narration_en.txt -> voice.mp3 + timing.json + captions.srt/.ass

Uso:
  python scripts/voice_align.py                 # engine do config.yaml (edge)
  python scripts/voice_align.py --engine kokoro --model <kokoro.onnx> --voices <voices.bin>

Fluxo (nao inventa tempos: tudo medido no audio real):
  1. TTS do texto EXACTO de narration/narration_en.txt
  2. word timestamps (Edge-TTS WordBoundary | faster-whisper | proporcional)
  3. cada frame do manifest casa a sua narration_span com as palavras -> start/end
  4. grava timing.json + captions.srt + captions.ass (legenda queimavel)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import subprocess
import sys
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, find_ffmpeg, load_config, read_json, rp, run, write_json  # noqa: E402

_NONALNUM = re.compile(r"[^a-z0-9]+")


def norm(tok: str) -> str:
    return _NONALNUM.sub("", tok.lower())


def tokenize(text: str) -> list[str]:
    return re.findall(r"\S+", text)


# --------------------------------------------------------------------- TTS
def synth_edge(text: str, voice: str, out_mp3: Path) -> list[dict]:
    """Edge-TTS: 1 request -> audio mp3 + WordBoundary (offset/dur em ticks de 100ns)."""
    import edge_tts

    words: list[dict] = []
    buf = bytearray()

    async def _go() -> bytes:
        tts = edge_tts.Communicate(text, voice, boundary="WordBoundary")
        async for ch in tts.stream():
            if ch.get("type") == "audio":
                buf.extend(ch["data"])
            elif ch.get("type") == "WordBoundary":
                off = (ch.get("offset") or 0) / 1e7
                dur = (ch.get("duration") or 0) / 1e7
                w = (ch.get("text") or "").strip()
                if w:
                    words.append({"w": w, "t0": round(off, 3), "t1": round(off + dur, 3)})
        return bytes(buf)

    data = asyncio.run(_go())
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    out_mp3.write_bytes(data)
    if not words:
        raise RuntimeError("Edge-TTS devolveu 0 WordBoundary (texto vazio ou 403?)")
    return words


def synth_kokoro(text: str, model: str, voices: str, voice: str, out_wav: Path) -> list[dict]:
    """Kokoro local (Apache-2.0). Nao da word boundaries -> alinhado por whisper
    ou proporcional (ver align_words)."""
    import numpy as np
    import soundfile as sf
    from kokoro_onnx import Kokoro

    k = Kokoro(model, voices)
    samples, sr = k.create(text, voice=voice, speed=1.0, lang="en-us")
    audio = np.concatenate(samples)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(out_wav, audio, sr)
    return []


# ------------------------------------------------------------------ alignment
def _compatible_av_open(open_file):
    def open_compat(*args, **kwargs):
        kwargs.pop("metadata_errors", None)
        return open_file(*args, **kwargs)
    return open_compat


def _external_audio_path(path: str) -> Path:
    p = Path(path)
    return (p if p.is_absolute() else ROOT / p).resolve()


def map_tokens(nar_toks: list[str], bnd: list[dict]) -> list[tuple[float, float] | None]:
    """Casa cada token da narracao com o(s) boundary(s) equivalentes."""
    a = [norm(t) for t in nar_toks]
    b = [norm(w["w"]) for w in bnd]
    out: list[tuple[float, float] | None] = [None] * len(a)
    sm = SequenceMatcher(None, a, b, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("equal", "replace") and (i2 - i1) == (j2 - j1):
            for k in range(i2 - i1):
                out[i1 + k] = (bnd[j1 + k]["t0"], bnd[j1 + k]["t1"])
        elif tag == "replace":
            # mesmo nr de tokens mas texto diferente: alinha por ordem
            span = max(i2 - i1, j2 - j1)
            for k in range(span):
                if i1 + k < i2 and j1 + k < j2:
                    out[i1 + k] = (bnd[j1 + k]["t0"], bnd[j1 + k]["t1"])
    # tokens sem match herdam o tempo do vizinho mais proximo
    last = None
    for i, v in enumerate(out):
        if v is None and last is not None:
            out[i] = last
        elif v is not None:
            last = v
    nxt = None
    for i in range(len(out) - 1, -1, -1):
        if out[i] is None and nxt is not None:
            out[i] = nxt
        elif out[i] is not None:
            nxt = out[i]
    return out


def align_words(audio: Path, text: str, engine: str, bnd: list[dict]) -> tuple[list[dict], str]:
    """Devolve [(nar_token, t0, t1)] + fonte do alinhamento."""
    nar_toks = tokenize(text)
    if engine == "edge" and bnd:
        mapped = map_tokens(nar_toks, bnd)
        words = [{"i": i, "w": t, "t0": m[0], "t1": m[1]}
                 for i, (t, m) in enumerate(zip(nar_toks, mapped)) if m]
        return words, "edge-tts WordBoundary"

    # fallback: faster-whisper (word timestamps reais)
    try:
        import av
        from faster_whisper import WhisperModel
        original_open = av.open
        av.open = _compatible_av_open(original_open)
        try:
            model = WhisperModel("base", device="cpu", compute_type="int8")
            segs, _ = model.transcribe(str(audio), word_timestamps=True, vad_filter=True)
            ww = []
            for s in segs:
                for w in (s.words or []):
                    ww.append({"w": w.word.strip(), "t0": round(w.start, 3), "t1": round(w.end, 3)})
        finally:
            av.open = original_open
        if ww:
            mapped = map_tokens(nar_toks, ww)
            return ([{"i": i, "w": t, "t0": m[0], "t1": m[1]}
                     for i, (t, m) in enumerate(zip(nar_toks, mapped)) if m],
                    "faster-whisper")
    except ImportError:
        pass
    except Exception as e:  # pragma: no cover
        print(f"  whisper falhou ({str(e)[:100]}) -> proporcional")

    # ultimo recurso: proporcional por caracteres + pausas de pontuacao
    dur = probe_duration(audio)
    weights = [len(w) + (1.5 if re.search(r"[.!?…]$", w) else 0.7 if re.search(r"[,;:—]$", w) else 0)
               for w in nar_toks]
    total = sum(weights) or 1
    t, out = 0.0, []
    for i, (w, wt) in enumerate(zip(nar_toks, weights)):
        d = max(0.08, dur * wt / total)
        out.append({"i": i, "w": w, "t0": round(t, 3), "t1": round(t + d, 3)})
        t += d
    return out, "proporcional (instala faster-whisper p/ timestamps reais)"


def probe_duration(path: Path) -> float:
    from common import find_ffprobe
    ok, log = run([find_ffprobe(), "-v", "error", "-show_entries", "format=duration",
                   "-of", "default=nw=1:nk=1", str(path)])
    try:
        return float(log.strip().splitlines()[0])
    except Exception:
        return 0.0


def detect_onset(audio: Path, first_word_t0: float) -> float:
    """Correcao de sync: 1o som audivel (silencedetect) vs 1a palavra. 0 se nao ha drift."""
    ff = find_ffmpeg()
    ok, log = run([ff, "-hide_banner", "-i", str(audio), "-af",
                   "silencedetect=noise=-45dB:d=0.05", "-f", "null", "-"], timeout=300)
    if not ok:
        return 0.0
    m = re.search(r"silence_end:\s*([\d.]+)", log)
    if not m:
        return 0.0
    onset = float(m.group(1))
    drift = onset - first_word_t0
    return round(max(-0.3, min(0.3, drift)), 3)


# ------------------------------------------------------------------ captions
def wrap_text(txt: str, max_chars: int) -> str:
    words = txt.split()
    lines, cur = [], ""
    for w in words:
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= max_chars:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return "\\N".join(lines)


def caption_cues(words: list[dict], max_chars: int, max_words: int = 3) -> list[dict]:
    cues, current = [], []
    for word in words:
        candidate = current + [word]
        text = " ".join(item["w"] for item in candidate)
        if current and (len(candidate) > max_words or len(wrap_text(text, max_chars).split("\\N")) > 2):
            cues.append({"text": " ".join(item["w"] for item in current),
                         "start": current[0]["t0"], "end": current[-1]["t1"]})
            current = [word]
        else:
            current = candidate
    if current:
        cues.append({"text": " ".join(item["w"] for item in current),
                     "start": current[0]["t0"], "end": current[-1]["t1"]})
    return cues


def fmt_srt(t: float) -> str:
    h, r = divmod(max(0.0, t), 3600)
    m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s % 1) * 1000)):03d}"


def fmt_ass(t: float) -> str:
    h, r = divmod(max(0.0, t), 3600)
    m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{int(s):02d}.{int((s % 1) * 100):02d}"


def write_srt(cues: list[dict], out: Path, max_chars: int) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    parts = []
    for i, cue in enumerate(cues, 1):
        txt = wrap_text(cue["text"], max_chars).replace("\\N", "\n")
        parts.append(f"{i}\n{fmt_srt(cue['start'])} --> {fmt_srt(cue['end'])}\n{txt}\n")
    out.write_text("\n".join(parts), encoding="utf-8")


def write_ass(cues: list[dict], out: Path, cfg: dict, W: int, H: int) -> None:
    c = cfg["captions"]
    head = ("[Script Info]\nScriptType: v4.00+\nWrapStyle: 0\nScaledBorderAndShadow: yes\n"
            f"PlayResX: {W}\nPlayResY: {H}\n"
            "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,"
            "OutlineColour,BackColour,Bold,Italic,BorderStyle,Outline,Shadow,Alignment,"
            "MarginL,MarginR,MarginV,Encoding\n"
            f"Style: Cap,{c['font']},{c['font_size']},{c['primary']},{c['primary']},"
            f"{c['outline_color']},&H00000000,0,0,1,{c['outline']},{c['shadow']},2,"
            f"60,60,{c['margin_v']},1\n"
            # Format de 10 campos (padrao libass): com 5 campos o texto perde-se.
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR,"
            " MarginV, Effect, Text\n")
    body = ""
    for cue in cues:
        body += (f"Dialogue: 0,{fmt_ass(cue['start'])},{fmt_ass(cue['end'])},Cap,,0,0,0,,"
                 f"{wrap_text(cue['text'], c['max_chars_per_line'])}\n")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(head + body, encoding="utf-8")


# ---------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default="", help="edge | kokoro (default: config.yaml)")
    ap.add_argument("--voice", default="", help="edge voice ou kokoro voice")
    ap.add_argument("--model", default="", help="kokoro .onnx")
    ap.add_argument("--voices", default="", help="kokoro voices.bin")
    ap.add_argument("--force", action="store_true", help="re-sintetiza mesmo que ja exista")
    ap.add_argument("--audio", default="", help="usa audio externo (ex.: ElevenLabs mp3); salta o TTS")
    args = ap.parse_args()

    cfg = load_config()
    tcfg = cfg["tts"]
    engine = args.engine or tcfg.get("engine", "edge")
    voice = args.voice or (tcfg.get("edge_voice") if engine == "edge" else tcfg.get("kokoro_voice"))
    if args.audio:
        engine = "external"

    text = rp(cfg, "narration_text").read_text(encoding="utf-8").strip()
    manifest = json.loads(rp(cfg, "manifest").read_text(encoding="utf-8"))
    spans = [(f["id"], f["narration_span"]) for f in manifest["frames"]]

    audio = rp(cfg, "voice")
    words_path = rp(cfg, "voice_words")
    bnd: list[dict] = []
    if args.audio:                       # audio externo (ex.: ElevenLabs): salta o TTS
        audio = _external_audio_path(args.audio)
        print(f"TTS externo: {audio.name} ({audio.stat().st_size // 1024} KB)")
    elif engine == "edge":
        audio = audio.with_suffix(".mp3")
    else:
        audio = audio.with_suffix(".wav")
    if args.audio:
        pass
    elif not args.force and audio.exists() and words_path.exists():
        bnd = read_json(words_path, {}).get("words", [])
        print(f"  audio ja existe ({audio.name}) — usa --force para re-sintetizar")
    else:
        print(f"TTS [{engine}] voz={voice} ({len(text)} chars)")
        if engine == "edge":
            bnd = synth_edge(text, voice, audio)
        elif engine == "kokoro":
            model = args.model or tcfg.get("kokoro_model")
            voices = args.voices or str(audio.parent / "voices.bin")
            if not model or not Path(model).exists():
                print("ERRO: kokoro model .onnx em falta. Define em config.yaml "
                      "(tts.kokoro_model) ou --model. Download manual em "
                      "https://huggingface.co/hexgrad/Kokoro-82M-v1.0-ONNX")
                return 2
            bnd = synth_kokoro(text, model, voices, voice, audio)
        else:
            print(f"engine desconhecido: {engine}")
            return 2
        write_json(words_path, {"engine": engine, "voice": voice, "words": bnd})

    words, source = align_words(audio, text, engine, bnd)
    print(f"  alinhamento: {source} ({len(words)} palavras)")

    if words:
        corr = detect_onset(audio, words[0]["t0"])
        print(f"  drift 1o som vs 1a palavra: {corr:+.3f}s")
        if abs(corr) > 0.01:
            words = [{"i": w.get("i"), "w": w["w"], "t0": round(max(0.0, w["t0"] + corr), 3),
                      "t1": round(max(0.0, w["t1"] + corr), 3)} for w in words]
    else:
        corr = 0.0

    dur = probe_duration(audio)

    # casa cada narration_span com as palavras -> start/end do frame
    norm_nar = [norm(t) for t in tokenize(text)]
    tok_time = {w["i"]: (w["t0"], w["t1"]) for w in words if "i" in w}
    cursor, frames, missing = 0, [], []
    for fid, span in spans:
        sp = [norm(t) for t in tokenize(span)]
        found = -1
        for i in range(cursor, len(norm_nar) - len(sp) + 1):
            if norm_nar[i:i + len(sp)] == sp:
                found = i
                break
        if found < 0:
            missing.append((fid, span))
            continue
        cursor = found + len(sp)
        times = [tok_time[i] for i in range(found, found + len(sp)) if i in tok_time]
        if not times:
            missing.append((fid, span))
            continue
        frames.append({"id": fid, "span": span, "start": round(times[0][0], 3),
                       "end": round(times[-1][1], 3), "token_index": found})
    if missing:
        print("ERRO: spans nao encontrados na narracao:", missing)
        return 3

    # end do frame = inicio do seguinte (corte exacto no audio)
    for i, f in enumerate(frames):
        f["end"] = round(frames[i + 1]["start"], 3) if i + 1 < len(frames) else round(dur, 3)
        f["end"] = max(f["end"], f["start"] + 0.2)

    timing = {"project": manifest.get("video_id"), "audio": str(audio), "duration": round(dur, 3),
              "fps": manifest.get("fps"), "engine": engine, "voice": voice,
              "align_source": source, "sync_correction": corr,
              "words": [{"w": w["w"], "t0": w["t0"], "t1": w["t1"]} for w in words],
              "frames": frames}
    write_json(rp(cfg, "timing"), timing)
    cues = caption_cues(
        timing["words"],
        cfg["captions"]["max_chars_per_line"],
        max_words=cfg["captions"].get("max_words", 3),
    )
    write_srt(cues, rp(cfg, "captions_srt"), cfg["captions"]["max_chars_per_line"])
    write_ass(cues, rp(cfg, "captions_ass"), cfg, cfg["video"]["width"], cfg["video"]["height"])
    print(f"OK: {len(frames)} frames cronometrados, audio {dur:.2f}s")
    print(f"  -> {rp(cfg,'timing').name}, {rp(cfg,'captions_srt').name}, {rp(cfg,'captions_ass').name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
