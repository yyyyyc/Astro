"""Compress and rename the Moon of Transit forecast videos for the landing page.

Input names (as exported):  "House 1 – Version 1 – 1-1.mp4"   (1:1)
                            "House 1 – Version 1 – 916.mp4"   (9:16)
Output names:               house-01-v1-square.mp4 / house-01-v1-portrait.mp4  (+ .jpg poster)

Usage:  python prepare_moon_videos.py <input folder> <output folder>
The input folder is searched with its subfolders. Needs ffmpeg: either on PATH, or the bundled one from
`pip install imageio-ffmpeg` (in requirements.txt). Files already in the output folder are skipped.
The compression settings live in moon_video.py and are the same as for an upload on /admin/moon-forecasts.
"""
import re
import sys
from pathlib import Path

import moon_video

NAME_RE = re.compile(r"house\s*(\d+).*?version\s*(\d+).*?(1-1|1x1|916|9-16|9x16)\.mp4$", re.I)
SHAPES = {"1-1": "square", "1x1": "square", "916": "portrait", "9-16": "portrait", "9x16": "portrait"}
SCALE = moon_video.SCALE  # same settings as the upload on /admin/moon-forecasts


def target_name(src: Path):
    m = NAME_RE.search(src.name)
    if not m:
        return None
    house, version, shape = int(m.group(1)), int(m.group(2)), SHAPES[m.group(3).lower()]
    if not 1 <= house <= 12:
        return None
    return f"house-{house:02d}-v{version}-{shape}", shape


FFMPEG = None


def main():
    global FFMPEG
    # The Windows console code page (cp1252) cannot print "→" or Hebrew file names
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src_dir, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    FFMPEG = moon_video.find_ffmpeg()
    if FFMPEG is None:
        sys.exit("ffmpeg not found. Install it with: python -m pip install imageio-ffmpeg")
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
            moon_video.compress(FFMPEG, src, partial, shape)
            partial.replace(video)  # only a finished file gets the final name, so a rerun redoes an interrupted one
        if not poster.exists():
            moon_video.make_poster(FFMPEG, video, poster)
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
