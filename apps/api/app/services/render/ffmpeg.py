"""ffmpeg / ffprobe helpers: encoding, probing and verification."""
from __future__ import annotations

import json
import subprocess
import tempfile
from collections.abc import Iterable
from pathlib import Path

from app.core.config import settings

from app.services.render.rasterizer import RenderError


def _ffmpeg() -> str:
    return settings.ffmpeg_path


def _ffprobe() -> str:
    return settings.ffprobe_path


def probe(path: str | Path) -> dict:
    proc = subprocess.run(
        [_ffprobe(), "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
        capture_output=True, text=True, timeout=120,
    )
    if proc.returncode != 0:
        raise RenderError(f"ffprobe failed: {proc.stderr[:400]}")
    return json.loads(proc.stdout)


def probe_duration(path: str | Path) -> float:
    try:
        return float(probe(path)["format"]["duration"])
    except (KeyError, ValueError, RenderError):
        return 0.0


def decode_audio(source: str | Path, dest: str | Path, sample_rate: int = 44100) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [_ffmpeg(), "-y", "-i", str(source), "-ac", "1", "-ar", str(sample_rate), "-vn", str(dest)],
        capture_output=True, text=True, timeout=300,
    )
    if proc.returncode != 0 or not dest.exists():
        raise RenderError(f"Audio decode failed: {proc.stderr[-400:]}")
    return dest


def _escape_filter_path(path: str) -> str:
    p = str(path).replace("\\", "/")
    return p.replace(":", "\\:").replace("'", "\\'")


def encode_video(
    frame_paths: Iterable[Path],
    fps: int,
    audio_path: Path | None,
    out_path: Path,
    *,
    format: str = "mp4",
    burn_srt: Path | None = None,
) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    log_file = tempfile.NamedTemporaryFile(delete=False, suffix=".log")
    cmd = [_ffmpeg(), "-y", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "png", "-i", "-"]
    if audio_path and audio_path.exists():
        cmd += ["-i", str(audio_path)]
    vf = []
    if burn_srt and burn_srt.exists():
        vf.append(f"subtitles='{_escape_filter_path(str(burn_srt))}'")
    if format == "webm":
        cmd += ["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "32", "-row-mt", "1", "-pix_fmt", "yuv420p", "-deadline", "good", "-cpu-used", "3"]
        if audio_path:
            cmd += ["-c:a", "libopus", "-b:a", "128k"]
    else:
        cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p"]
        if audio_path:
            cmd += ["-c:a", "aac", "-b:a", "192k"]
        cmd += ["-movflags", "+faststart"]
    if vf:
        cmd += ["-vf", ",".join(vf)]
    if audio_path:
        cmd += ["-shortest"]
    cmd += [str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log_file)
    try:
        assert proc.stdin is not None
        for frame in frame_paths:
            proc.stdin.write(Path(frame).read_bytes())
        proc.stdin.close()
        code = proc.wait(timeout=1800)
    except BrokenPipeError:
        code = proc.wait(timeout=60)
    finally:
        log_file.close()
    if code != 0:
        log = Path(log_file.name).read_text(errors="replace")[-1200:]
        Path(log_file.name).unlink(missing_ok=True)
        raise RenderError(f"ffmpeg encode failed (exit {code}): {log}")
    Path(log_file.name).unlink(missing_ok=True)
    if not out_path.exists() or out_path.stat().st_size == 0:
        raise RenderError("ffmpeg produced no output")
    return out_path


def make_gif(video_path: Path, out_path: Path, fps: int = 12, width: int = 640) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    filter_graph = (
        f"fps={fps},scale={width}:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=192[p];[s1][p]paletteuse=dither=bayer"
    )
    proc = subprocess.run(
        [_ffmpeg(), "-y", "-i", str(video_path), "-vf", filter_graph, "-loop", "0", str(out_path)],
        capture_output=True, text=True, timeout=900,
    )
    if proc.returncode != 0:
        raise RenderError(f"GIF conversion failed: {proc.stderr[-500:]}")
    return out_path


def verify_video(path: Path, expected_duration: float | None = None) -> dict:
    info = probe(path)
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if video is None:
        raise RenderError("Rendered file has no video stream")
    duration = float(info.get("format", {}).get("duration") or 0)
    if duration <= 0:
        raise RenderError("Rendered file has zero duration")
    if expected_duration and abs(duration - expected_duration) > max(2.0, expected_duration * 0.15):
        raise RenderError(f"Rendered duration {duration:.1f}s does not match expected {expected_duration:.1f}s")
    return {
        "duration": duration,
        "width": video.get("width"),
        "height": video.get("height"),
        "video_codec": video.get("codec_name"),
        "audio_codec": audio.get("codec_name") if audio else None,
        "size": int(info.get("format", {}).get("size") or 0),
    }
