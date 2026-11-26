"""Download FFmpeg portable (Gyan essentials) para tools/ffmpeg. Evita winget encravado."""
import os, sys, zipfile, urllib.request

URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
DEST = os.path.join(os.path.dirname(__file__), "..", "tools", "ffmpeg.zip")
OUTDIR = os.path.join(os.path.dirname(__file__), "..", "tools")

def main():
    os.makedirs(OUTDIR, exist_ok=True)
    exe = os.path.join(OUTDIR, "ffmpeg", "bin", "ffmpeg.exe")
    if os.path.exists(exe):
        print(f"OK ja existe: {exe}")
        return
    print(f"A descarregar {URL} ... (~80MB)")
    urllib.request.urlretrieve(URL, DEST)
    print("A extrair...")
    with zipfile.ZipFile(DEST, "r") as z:
        z.extractall(os.path.join(OUTDIR, "ffmpeg_tmp"))
    import glob, shutil
    inner = glob.glob(os.path.join(OUTDIR, "ffmpeg_tmp", "ffmpeg-*"))[0]
    target = os.path.join(OUTDIR, "ffmpeg")
    if os.path.exists(target):
        shutil.rmtree(target)
    shutil.move(inner, target)
    shutil.rmtree(os.path.join(OUTDIR, "ffmpeg_tmp"), ignore_errors=True)
    os.remove(DEST)
    print(f"OK: {os.path.join(target, 'bin', 'ffmpeg.exe')}")

if __name__ == "__main__":
    main()
