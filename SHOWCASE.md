# SVG Studio — Showcase

![SVG Studio poster](showcase/poster.png)

## Scene library

Every scene template, rendered by the real SVG engine (not mockups). Each is a layered,
editable SVG document with its own animation tracks.

![Scene gallery](showcase/scene-gallery.png)

## Character studio

One character definition generates nine poses and seven expressions as pure SVG, reused
across scenes and episodes.

![Character sheet](showcase/character-sheet.png)

---

The `.svg` sources live next to the PNGs in [`docs/showcase/`](showcase). Regenerate
everything (poster, gallery, character sheet) with:

```bash
apps/api/.venv/Scripts/python scripts/generate_showcase.py   # Windows
apps/api/.venv/bin/python scripts/generate_showcase.py        # macOS/Linux
```
