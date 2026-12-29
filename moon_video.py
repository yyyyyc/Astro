"""Forecast videos: compression (ffmpeg) and storage in a Cloudflare R2 bucket.

Used by app.py (upload from /admin/moon-forecasts, the forecast text pages and /admin/general-videos) and by
prepare_moon_videos.py (local batch), so both shrink a video the same way.

File names in the bucket:
    Moon of Transit: house-01-v1-square.mp4 + house-01-v1-square.jpg (poster), ... (version = forecast group)
    Tertiary I, Tertiary II, Secondary: tertiary1/text-07-square.mp4 + .jpg, tertiary2/..., secondary/..., progressed_sun/...
                     (one per forecast text, by forecast_id)
    General videos:  general/video-7-portrait.mp4 + .jpg (one per tbl_general_videos row, by id)

Environment (R2 → Manage R2 API Tokens → token with Object Read & Write on the bucket):
    R2_ACCOUNT_ID         Cloudflare account id (the S3 endpoint is https://<id>.r2.cloudflarestorage.com)
    R2_ACCESS_KEY_ID      access key of the R2 API token
    R2_SECRET_ACCESS_KEY  secret of the R2 API token
    R2_BUCKET             bucket name
    R2_VIDEO_PREFIX       optional folder inside the bucket (e.g. "moon"); empty = bucket root.
                          MOON_VIDEO_BASE_URL must point at the same place.
    MOON_VIDEO_FFMPEG_THREADS  encoder threads on the server (default 2; keeps memory low on a small instance)
"""
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time

# Short side 720 px: sharp on phones, small files. CRF 28 ≈ 3–8 MB for a 1–2 minute square video.
# square = 1:1, portrait = 9:16, landscape = 16:9 (general videos only).
SCALE = {"square": (720, 720), "portrait": (720, 1280), "landscape": (1280, 720)}
CRF = 28
PRESET = "slow"
# Sound clean-up for camera recordings: cut rumble below 80 Hz, take steady background noise off, even loudness
# (-16 LUFS, the usual level for social video); loudnorm works at 192 kHz inside, so resample back to 48 kHz.
# The closing aformat names the channel layout: without it an older ffmpeg (4.4, the server's) cannot choose one
# after aresample and fails with "Failed to inject frame into filter network: Invalid argument".
CLEAN_AUDIO = ("highpass=f=80,afftdn=nf=-25,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,"
               "aformat=channel_layouts=mono|stereo")
CACHE_CONTROL = "public, max-age=86400"  # URLs carry ?v=<upload time>, so a replaced video is never served stale
LIST_TTL = 60  # seconds the bucket listing is cached in each worker


MOON_PREFIX = "house-"


def video_stem(house, version, shape="square"):
    return f"{MOON_PREFIX}{int(house):02d}-v{int(version)}-{shape}"


def text_stem(folder, forecast_id, shape="square"):
    """Video of one forecast text of a technique, e.g. tertiary1/text-07-square."""
    return f"{folder}/text-{int(forecast_id):02d}-{shape}"


GENERAL_PREFIX = "general/"


def general_stem(video_id, shape):
    """File name (without extension) of a general video, e.g. general/video-7-portrait."""
    return f"{GENERAL_PREFIX}video-{int(video_id)}-{shape}"


# ── ffmpeg ────────────────────────────────────────────────────────────────────
def find_ffmpeg():
    """The binary bundled with the imageio-ffmpeg package (a recent ffmpeg), else ffmpeg on PATH; None if neither.
    The bundled one comes first: the server's system ffmpeg is an old version (4.4)."""
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which("ffmpeg")


def _run(cmd):
    """Run ffmpeg; on failure raise RuntimeError with the end of its error output."""
    with tempfile.TemporaryFile() as err:
        result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=err)
        if result.returncode != 0:
            err.seek(0)
            tail = err.read().decode("utf-8", "replace").strip().splitlines()[-3:]
            raise RuntimeError("ffmpeg failed: " + " | ".join(tail))


def probe_duration(ffmpeg, src):
    """Length of a media file in seconds, read from ffmpeg's header output; None if unknown."""
    result = subprocess.run([ffmpeg, "-hide_banner", "-i", str(src)], capture_output=True)
    m = re.search(rb"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", result.stderr)
    if not m:
        return None
    h, mnt, s = m.groups()
    return int(h) * 3600 + int(mnt) * 60 + float(s)


def compress(ffmpeg, src, dst, shape="square", on_progress=None, threads=None, fit="pad", duration=None,
             trim_start=None, trim_end=None, clean_audio=False):
    """Shrink a video to the shape's size (SCALE), H.264 CRF 28, AAC 96k, fast start.
    fit="pad": the whole picture, black bars added to reach the shape (uploaded exports).
    fit="crop": fill the shape and cut the centre out (camera recordings, which are 16:9 / 4:3).
    on_progress(fraction 0..1) is called while encoding when the length of the input is known; duration
    (seconds) is used when the file does not say (WebM from a browser recorder often has no duration).
    trim_start / trim_end (seconds, either may be None): keep only that part (the recorder's Trim).
    clean_audio: run CLEAN_AUDIO on the sound (a file without sound is fine)."""
    w, h = SCALE[shape]
    if fit == "crop":
        vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1"
    else:
        vf = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"
    cmd = [ffmpeg, "-y", "-hide_banner", "-nostats", "-i", str(src)]
    # As output options: decoded from the start and cut exactly (a browser WebM often has no seek index)
    if trim_start:
        cmd += ["-ss", f"{trim_start:.2f}"]
    if trim_end:
        cmd += ["-t", f"{trim_end - (trim_start or 0):.2f}"]
    if clean_audio:
        cmd += ["-af", CLEAN_AUDIO]
    cmd += ["-vf", vf,
           "-c:v", "libx264", "-preset", PRESET, "-crf", str(CRF), "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart"]
    if threads:
        cmd += ["-threads", str(threads)]
    if on_progress is None:
        _run(cmd + [str(dst)])
        return
    duration = probe_duration(ffmpeg, src) or duration
    if duration and (trim_start or trim_end):
        duration = min(duration, trim_end or duration) - (trim_start or 0)
    with tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(cmd + ["-progress", "pipe:1", str(dst)],
                                stdout=subprocess.PIPE, stderr=err)
        for line in proc.stdout:
            m = re.match(rb"out_time_us=(\d+)", line)
            if m and duration:
                on_progress(min(1.0, int(m.group(1)) / 1e6 / duration))
        if proc.wait() != 0:
            err.seek(0)
            tail = err.read().decode("utf-8", "replace").strip().splitlines()[-3:]
            raise RuntimeError("ffmpeg failed: " + " | ".join(tail))


def make_poster(ffmpeg, video, jpg):
    """Poster frame (.jpg) from second 1 of the video (the first frame for a shorter video)."""
    try:
        _run([ffmpeg, "-y", "-hide_banner", "-ss", "1", "-i", str(video), "-frames:v", "1", "-q:v", "4", str(jpg)])
    except RuntimeError:
        _run([ffmpeg, "-y", "-hide_banner", "-i", str(video), "-frames:v", "1", "-q:v", "4", str(jpg)])
    if not os.path.isfile(jpg) or os.path.getsize(jpg) == 0:
        raise RuntimeError("ffmpeg made no poster frame")


# ── Cloudflare R2 (S3 API) ────────────────────────────────────────────────────
_client = None
_client_lock = threading.Lock()


def r2_config():
    """R2 settings from the environment, or None when any required one is missing."""
    keys = ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
    cfg = {k: os.environ.get(k, "").strip() for k in keys}
    if not all(cfg.values()):
        return None
    prefix = os.environ.get("R2_VIDEO_PREFIX", "").strip().strip("/")
    cfg["prefix"] = f"{prefix}/" if prefix else ""
    return cfg


def r2_missing_settings():
    return [k for k in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
            if not os.environ.get(k, "").strip()]


def _r2():
    global _client
    with _client_lock:
        if _client is None:
            import boto3
            from botocore.config import Config
            cfg = r2_config()
            _client = boto3.client(
                "s3",
                endpoint_url=f"https://{cfg['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                aws_access_key_id=cfg["R2_ACCESS_KEY_ID"],
                aws_secret_access_key=cfg["R2_SECRET_ACCESS_KEY"],
                region_name="auto",
                config=Config(signature_version="s3v4", connect_timeout=3, read_timeout=20,
                              retries={"max_attempts": 2}),
            )
        return _client


def upload(path, name, content_type):
    """Upload a local file to the bucket as <prefix><name> (overwrites)."""
    cfg = r2_config()
    _r2().upload_file(str(path), cfg["R2_BUCKET"], cfg["prefix"] + name,
                      ExtraArgs={"ContentType": content_type, "CacheControl": CACHE_CONTROL})


def delete(names):
    """Delete files from the bucket (names without the prefix); raises if any could not be deleted."""
    cfg = r2_config()
    result = _r2().delete_objects(
        Bucket=cfg["R2_BUCKET"], Delete={"Objects": [{"Key": cfg["prefix"] + n} for n in names], "Quiet": True})
    if result.get("Errors"):
        raise RuntimeError("; ".join(f"{e.get('Key')}: {e.get('Message')}" for e in result["Errors"]))


_listings = {}  # name prefix -> {"at": unix time, "files": {...} or None}
_listing_lock = threading.Lock()


def list_videos(force=False, name_prefix=MOON_PREFIX):
    """{file name: last-modified unix time} of the files in the bucket whose name starts with name_prefix
    (house-* = Moon of Transit, tertiary1/ = Tertiary I, ...), cached LIST_TTL seconds.
    None when R2 is not configured or the bucket cannot be read (the caller falls back to fixed names)."""
    if r2_config() is None:
        return None
    with _listing_lock:
        listing = _listings.setdefault(name_prefix, {"at": 0.0, "files": None})
        if not force and time.time() - listing["at"] < LIST_TTL:
            return listing["files"]
        cfg = r2_config()
        try:
            files = {}
            pages = _r2().get_paginator("list_objects_v2").paginate(
                Bucket=cfg["R2_BUCKET"], Prefix=cfg["prefix"] + name_prefix)
            for page in pages:
                for obj in page.get("Contents", []):
                    files[obj["Key"][len(cfg["prefix"]):]] = int(obj["LastModified"].timestamp())
            # An empty Moon listing most likely means a wrong bucket or prefix: do not hide every video because
            # of it. A text technique starts with no videos, so an empty listing there is just "none yet".
            listing["files"] = files if (files or name_prefix != MOON_PREFIX) else None
        except Exception as exc:
            print(f"R2 listing failed: {exc}")  # the last good listing (if any) is kept
        listing["at"] = time.time()  # also after a failure, so a broken bucket is not asked on every request
        return listing["files"]
