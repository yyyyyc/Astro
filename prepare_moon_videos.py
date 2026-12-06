"""Compress and rename the Moon of Transit forecast videos for the landing page.

Input names (as exported):  "House 1 – Version 1 – 1-1.mp4"   (1:1)
                            "House 1 – Version 1 – 916.mp4"   (9:16)
Output names:               house-01-v1-square.mp4 / house-01-v1-portrait.mp4  (+ .jpg poster)

Usage:  python prepare_moon_videos.py <input folder> <output folder>
The input folder is searched with its subfolders. Needs ffmpeg: either on PATH, or the bundled one from
`pip install imageio-ffmpeg` (dev tool only, not in requirements.txt). Files already in the output folder are skipped.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

NAME_RE = re.compile(r"house\s*(\d+).*?version\s*(\d+).*?(1-1|1x1|916|9-16|9x16)\.mp4$", re.I)
SHAPES = {"1-1": "square", "1x1": "square", "916": "portrait", "9-16": "portrait", "9x16": "portrait"}
# Long side 720 px: sharp on phones, small files. CRF 28 ≈ 3–8 MB for a 1–2 minute video.
SCALE = {"square": "720:720", "portrait": "720:1280"}


def target_name(src: Path):
    m = NAME_RE.search(src.name)
    if not m:
        return None
    house, version, shape = int(m.group(1)), int(m.group(2)), SHAPES[m.group(3).lower()]
    if not 1 <= house <= 12:
        return None
    return f"house-{house:02d}-v{version}-{shape}", shape


def find_ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        sys.exit("ffmpeg not found. Install it with: python -m pip install imageio-ffmpeg")


FFMPEG = None


def run(cmd):
    subprocess.run([FFMPEG, *cmd[1:]], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def main():
    global FFMPEG
    # The Windows console code page (cp1252) cannot print "→" or Hebrew file names
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src_dir, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    FFMPEG = find_ffmpeg()
    out_dir.mkdir(parents=True, exist_ok=True)

    done, skipped = [], []
    for src in sorted(src_dir.rglob("*.mp4")):
        if out_dir.resolve() in src.resolve().parents:
            continue  # output inside the input folder
        target = target_name(src)
        if target is None:
            skipped.append(src.name)
            continue
        stem, shape = target
        video, poster = out_dir / f"{stem}.mp4", out_dir / f"{stem}.jpg"
        partial = out_dir / f"{stem}.partial.mp4"
        if not video.exists():
            print(f"{src.name}  →  {video.name}")
            w, h = SCALE[shape].split(":")
            run(["ffmpeg", "-y", "-i", str(src),
                 "-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2",
                 "-c:v", "libx264", "-preset", "slow", "-crf", "28", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(partial)])
            partial.replace(video)  # only a finished file gets the final name, so a rerun redoes an interrupted one
        if not poster.exists():
            run(["ffmpeg", "-y", "-ss", "1", "-i", str(video), "-frames:v", "1", "-q:v", "4", str(poster)])
        done.append((video.name, video.stat().st_size / 1_048_576))

    print()
    for name, mb in done:
        print(f"  {name:32s} {mb:5.1f} MB")
    print(f"\n{len(done)} videos ready in {out_dir}, total {sum(mb for _, mb in done):.0f} MB")
    if skipped:
        print("Not recognised (name must contain 'House N', 'Version N' and 1-1 or 916):")
        for name in skipped:
            print("  " + name)

    # Report houses missing a shape, so nothing goes live half-done
    have = {name for name, _ in done}
    versions = sorted({int(re.search(r"-v(\d+)-", n).group(1)) for n in have})
    for v in versions:
        missing = [f"house-{h:02d}-v{v}-{s}.mp4" for h in range(1, 13) for s in SCALE
                   if f"house-{h:02d}-v{v}-{s}.mp4" not in have]
        if missing:
            print(f"Version {v} is missing: " + ", ".join(missing))


if __name__ == "__main__":
    main()
