"""Real end-to-end render test: SVG frames -> resvg -> ffmpeg -> MP4.

Skipped automatically when Node/resvg or ffmpeg are not available on the machine.
"""
import shutil
import time
from pathlib import Path

import pytest

from app.core.config import settings
from app.services.render.rasterizer import Rasterizer


def _render_available() -> bool:
    if not shutil.which(settings.ffmpeg_path):
        return False
    return bool(Rasterizer().availability().get("ok"))


pytestmark = pytest.mark.skipif(not _render_available(), reason="ffmpeg or resvg helper not available")


def _wait_for_render(client, headers, render_id: str, timeout: float = 240) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        res = client.get(f"/api/v1/renders/{render_id}", headers=headers)
        assert res.status_code == 200, res.text
        job = res.json()
        if job["status"] in ("completed", "failed", "cancelled", "interrupted"):
            return job
        time.sleep(0.5)
    raise AssertionError(f"Render did not finish in {timeout}s")


def test_full_render_pipeline_mp4(client, user_token):
    headers, _ = user_token
    project = client.post("/api/v1/projects", json={
        "title": "Tiny Render", "story_type": "personal_story", "style": "dreamy",
        "aspect": "16:9", "width": 320, "height": 180, "fps": 8,
    }, headers=headers).json()
    gen = client.post(f"/api/v1/projects/{project['id']}/generate",
                      json={"brief": "A two scene story about a lighthouse.", "duration": 6}, headers=headers)
    assert gen.status_code == 200, gen.text

    res = client.post(
        f"/api/v1/renders?project_id={project['id']}",
        json={"format": "mp4", "width": 320, "height": 180, "fps": 8,
              "include_narration": False, "include_music": True},
        headers=headers,
    )
    assert res.status_code == 200, res.text
    render_id = res.json()["id"]

    final = _wait_for_render(client, headers, render_id)
    assert final["status"] == "completed", final.get("error")
    assert final["progress"] == 100
    assert final["output_size"] > 1000

    download = client.get(f"/api/v1/renders/{render_id}/download", headers=headers)
    assert download.status_code == 200
    assert len(download.content) == final["output_size"]

    exports = client.get(f"/api/v1/exports?render_id={render_id}", headers=headers).json()
    kinds = {e["kind"] for e in exports}
    assert {"video", "srt", "script"} <= kinds
    srt = next(e for e in exports if e["kind"] == "srt")
    srt_content = client.get(f"/api/v1/exports/{srt['id']}/download", headers=headers)
    assert srt_content.status_code == 200 and b"-->" in srt_content.content

    # Verify the encoded file with ffprobe.
    from app.services.render import ffmpeg as ff

    job_row = client.get(f"/api/v1/renders/{render_id}", headers=headers).json()
    out_path = settings.storage_path / job_row["output_path"]
    assert out_path.exists()
    info = ff.verify_video(out_path)
    assert info["video_codec"] == "h264"
    assert info["audio_codec"] == "aac"
    assert info["duration"] > 3


def test_render_retry_and_segment_cache(client, user_token):
    headers, _ = user_token
    project = client.post("/api/v1/projects", json={
        "title": "Cache Test", "style": "minimal", "width": 240, "height": 136, "fps": 6,
    }, headers=headers).json()
    gen = client.post(f"/api/v1/projects/{project['id']}/generate",
                      json={"brief": "A short calm story.", "duration": 5}, headers=headers)
    assert gen.status_code == 200, gen.text
    payload = {"format": "mp4", "width": 240, "height": 136, "fps": 6,
               "include_narration": False, "include_music": False}
    first = client.post(f"/api/v1/renders?project_id={project['id']}", json=payload, headers=headers).json()
    assert _wait_for_render(client, headers, first["id"])["status"] == "completed"

    cache_before = len(list((settings.storage_path / "cache" / "segments").glob("*")))
    second = client.post(f"/api/v1/renders?project_id={project['id']}", json=payload, headers=headers).json()
    assert _wait_for_render(client, headers, second["id"])["status"] == "completed"
    cache_after = len(list((settings.storage_path / "cache" / "segments").glob("*")))
    # The same scenes must not create new segment caches on the second run.
    assert cache_after == cache_before

    # Every export format is encodable from the same cached frames.
    for fmt in ("png_sequence", "gif", "webm"):
        job = client.post(
            f"/api/v1/renders?project_id={project['id']}",
            json={**payload, "format": fmt},
            headers=headers,
        ).json()
        final = _wait_for_render(client, headers, job["id"])
        assert final["status"] == "completed", f"{fmt}: {final.get('error')}"
        assert final["output_size"] > 0
