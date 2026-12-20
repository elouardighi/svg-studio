"""SVG sanitization.

Every SVG that enters the system from outside the compiler (AI output, uploads, MCP
resources) must pass through here. The policy is a strict allowlist: unknown elements
are dropped, event handlers and external references are stripped, and scripts can
never survive.
"""
import re
from xml.etree import ElementTree as ET

try:  # hardened parser when available
    from defusedxml.ElementTree import fromstring as safe_fromstring
except Exception:  # pragma: no cover
    safe_fromstring = ET.fromstring

ALLOWED_ELEMENTS = {
    "svg", "g", "defs", "title", "desc", "symbol", "use",
    "linearGradient", "radialGradient", "stop", "clipPath", "mask", "pattern",
    "path", "rect", "circle", "ellipse", "line", "polyline", "polygon",
    "text", "tspan",
    "filter", "feGaussianBlur", "feOffset", "feMerge", "feMergeNode",
    "feColorMatrix", "feFlood", "feComposite", "feBlend",
}

DANGEROUS_ELEMENTS = {"script", "foreignObject", "iframe", "object", "embed", "image"}

ALLOWED_ATTRIBUTES = {
    "id", "class", "style", "transform", "opacity", "fill", "fill-opacity",
    "stroke", "stroke-width", "stroke-opacity", "stroke-linecap", "stroke-linejoin",
    "stroke-dasharray", "stroke-dashoffset", "d", "x", "y", "x1", "y1", "x2", "y2",
    "width", "height", "cx", "cy", "r", "rx", "ry", "points", "dx", "dy",
    "font-family", "font-size", "font-weight", "font-style", "text-anchor",
    "dominant-baseline", "letter-spacing", "offset", "stop-color", "stop-opacity",
    "gradientUnits", "gradientTransform", "clip-path", "mask", "filter",
    "href", "preserveAspectRatio", "viewBox", "xmlns", "result", "in", "in2",
    "stdDeviation", "values", "type", "patternUnits", "patternTransform",
    "marker-end", "paint-order",
}

SAFE_STYLE_PROPERTIES = {
    "fill", "fill-opacity", "stroke", "stroke-width", "stroke-opacity",
    "stroke-dasharray", "stroke-dashoffset", "stroke-linecap", "stroke-linejoin",
    "opacity", "font-family", "font-size", "font-weight", "font-style",
    "text-anchor", "letter-spacing", "paint-order",
}

_UNSAFE_VALUE = re.compile(
    r"(javascript:|vbscript:|data:text/html|expression\s*\(|behavior\s*:|@import)", re.I
)
_EXTERNAL_URL = re.compile(r"url\(\s*['\"]?\s*(?!#)", re.I)


def _clean_style(style: str) -> str:
    kept = []
    for decl in style.split(";"):
        if ":" not in decl:
            continue
        prop, value = decl.split(":", 1)
        prop, value = prop.strip().lower(), value.strip()
        if prop in SAFE_STYLE_PROPERTIES and not _UNSAFE_VALUE.search(value) and not _EXTERNAL_URL.search(value):
            kept.append(f"{prop}:{value}")
    return ";".join(kept)


def _clean_attr(name: str, value: str) -> str | None:
    local = name.rsplit("}", 1)[-1].lower()
    if local.startswith("on"):
        return None
    if local in ("href", "xlink:href"):
        return value if value.startswith("#") else None
    if local in ("style",):
        cleaned = _clean_style(value)
        return cleaned or None
    if local in ("clip-path", "mask", "filter"):
        return value if value.strip().startswith("url(#") else None
    if local in ("fill", "stroke"):
        if _UNSAFE_VALUE.search(value) or _EXTERNAL_URL.search(value):
            return None
    if local not in ALLOWED_ATTRIBUTES:
        return None
    if _UNSAFE_VALUE.search(value):
        return None
    return value


def _walk(node: ET.Element) -> ET.Element | None:
    tag = node.tag.rsplit("}", 1)[-1]
    if tag in DANGEROUS_ELEMENTS or tag not in ALLOWED_ELEMENTS:
        return None
    cleaned = ET.Element(tag)
    for name, value in node.attrib.items():
        new_value = _clean_attr(name, value)
        if new_value is not None:
            cleaned.set(name.rsplit("}", 1)[-1], new_value)
    for child in list(node):
        cleaned_child = _walk(child)
        if cleaned_child is not None:
            cleaned.append(cleaned_child)
    if tag == "text" and not cleaned.text and node.text:
        cleaned.text = node.text  # text content is inert once tags are sanitized
    return cleaned


def sanitize_svg(svg: str) -> str:
    """Return a sanitized SVG string. Raises ValueError if not parseable SVG."""
    root = safe_fromstring(svg)
    if root.tag.rsplit("}", 1)[-1] != "svg":
        raise ValueError("Not an SVG document")
    cleaned = _walk(root)
    if cleaned is None:
        raise ValueError("SVG rejected by sanitizer")
    cleaned.set("xmlns", "http://www.w3.org/2000/svg")
    return ET.tostring(cleaned, encoding="unicode")


def sanitize_svg_fragment(fragment: str, width: int = 1920, height: int = 1080) -> str:
    """Sanitize an inner SVG fragment and return the cleaned inner markup."""
    wrapped = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">'
        f"{fragment}</svg>"
    )
    root = safe_fromstring(wrapped)
    if root.tag.rsplit("}", 1)[-1] != "svg":
        raise ValueError("Not an SVG fragment")
    parts = []
    for child in list(root):
        cleaned = _walk(child)
        if cleaned is not None:
            parts.append(ET.tostring(cleaned, encoding="unicode"))
    return "".join(parts)
