"""SVG rasterization through the Node resvg helper."""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from app.core.config import settings


class RenderError(Exception):
    pass


class Rasterizer:
    def __init__(self, helper_path: Path | None = None):
        self.helper = helper_path or settings.resvg_helper
        self.node = shutil.which("node") or shutil.which("nodejs")

    def availability(self) -> dict:
        if not self.node:
            return {"ok": False, "error": "Node.js is not installed"}
        if not self.helper.exists():
            return {"ok": False, "error": f"Renderer helper not found at {self.helper}"}
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "manifest.json"
            manifest.write_text(json.dumps({"check": True}))
            proc = subprocess.run(
                [self.node, str(self.helper), str(manifest)],
                capture_output=True, text=True, timeout=60,
            )
        try:
            data = json.loads(proc.stdout.strip().splitlines()[-1])
        except (json.JSONDecodeError, IndexError):
            data = {"ok": False, "error": (proc.stderr or proc.stdout or "helper failed")[:300]}
        return data

    def rasterize(self, svg_strings: list[str], out_dir: Path, width: int | None = None) -> list[Path]:
        """Rasterize SVGs to PNGs in out_dir. Returns the PNG paths in order."""
        if not svg_strings:
            return []
        if not self.node:
            raise RenderError("Node.js is required for SVG rasterization")
        if not self.helper.exists():
            raise RenderError(f"Renderer helper not found at {self.helper}")
        out_dir.mkdir(parents=True, exist_ok=True)
        svg_dir = out_dir / "_svg"
        svg_dir.mkdir(exist_ok=True)
        frames = []
        for i, svg in enumerate(svg_strings):
            svg_path = svg_dir / f"f{i:06d}.svg"
            svg_path.write_text(svg, encoding="utf-8")
            frames.append({"input": str(svg_path), "output": str(out_dir / f"f{i:06d}.png")})
        manifest_path = out_dir / "_manifest.json"
        manifest_path.write_text(json.dumps({"frames": frames}))
        proc = subprocess.run(
            [self.node, str(self.helper), str(manifest_path)],
            capture_output=True, text=True, timeout=1800,
        )
        try:
            result = json.loads(proc.stdout.strip().splitlines()[-1])
        except (json.JSONDecodeError, IndexError):
            raise RenderError(f"Rasterizer failed: {(proc.stderr or proc.stdout)[:500]}")
        if not result.get("ok"):
            raise RenderError(f"Rasterizer failed: {json.dumps(result.get('errors', result))[:500]}")
        outputs = [Path(f["output"]) for f in frames]
        missing = [p for p in outputs if not p.exists()]
        if missing:
            raise RenderError(f"Rasterizer produced {len(outputs) - len(missing)}/{len(outputs)} frames")
        shutil.rmtree(svg_dir, ignore_errors=True)
        manifest_path.unlink(missing_ok=True)
        return outputs
