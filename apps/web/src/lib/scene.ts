import { tracksAt } from "@/lib/animation";
import type { Layer, SceneDocument, Track } from "@/lib/types";

const SHAPE_TAGS = new Set(["path", "line", "circle", "ellipse", "rect", "polyline", "polygon"]);

/** Assemble the static SVG for a scene (all layers at their base state). */
export function assembleSceneSvg(doc: SceneDocument): string {
  const width = doc.width || 1920;
  const height = doc.height || 1080;
  const defs = (doc.meta?.defs as string) || "";
  const layers = (doc.layers || [])
    .filter((l) => !l.hidden)
    .map(
      (l: Layer) =>
        `<g id="${l.id}" data-layer="${l.id}" data-origin="${(l.origin || [width / 2, height / 2]).join(",")}" opacity="${l.opacity ?? 1}">${l.svg}</g>`
    )
    .join("");
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${width} ${height}" width="100%" height="100%" preserveAspectRatio="xMidYMid meet">${defs ? `<defs>${defs}</defs>` : ""}${layers}</svg>`;
}

function applyProps(el: Element, props: Record<string, unknown>) {
  if ("opacity" in props) {
    let base = el.getAttribute("data-base-opacity");
    if (base === null) {
      base = el.getAttribute("opacity") ?? "1";
      el.setAttribute("data-base-opacity", base);
    }
    el.setAttribute("opacity", String(Number(base) * Number(props.opacity)));
  }
  if ("translate" in props || "scale" in props || "rotate" in props) {
    let base = el.getAttribute("data-base-transform");
    if (base === null) {
      base = el.getAttribute("transform") ?? "";
      el.setAttribute("data-base-transform", base);
    }
    const [ox, oy] = (el.getAttribute("data-origin") || "0,0").split(",").map(Number);
    let tr = "";
    if ("translate" in props) {
      const v = props.translate as number[];
      tr += `translate(${v[0]} ${v[1]}) `;
    }
    if ("rotate" in props) tr += `rotate(${props.rotate} ${ox} ${oy}) `;
    if ("scale" in props) tr += `translate(${ox} ${oy}) scale(${props.scale}) translate(${-ox} ${-oy}) `;
    el.setAttribute("transform", tr + base);
  }
  if ("fill" in props) el.setAttribute("fill", String(props.fill));
  if ("draw" in props) {
    const tag = el.tagName.toLowerCase();
    const shape: Element | null = SHAPE_TAGS.has(tag) ? el : el.querySelector("path,line,circle,ellipse,rect,polyline,polygon");
    if (shape) {
      shape.setAttribute("pathLength", "1");
      shape.setAttribute("stroke-dasharray", "1");
      shape.setAttribute("stroke-dashoffset", String(1 - Number(props.draw)));
    }
  }
}

/** Apply animation tracks at time t to an already-mounted scene SVG. */
export function applyFrame(host: HTMLElement, tracks: Track[] | undefined, t: number): void {
  const state = tracksAt(tracks, t);
  for (const [target, props] of Object.entries(state)) {
    const el = host.querySelector(`[id="${target.replace(/"/g, '\\"')}"]`);
    if (el) applyProps(el, props);
  }
}

export function sceneEndTime(tracks: Track[] | undefined): number {
  let end = 0;
  for (const tr of tracks || []) {
    for (const kf of tr.keyframes || []) end = Math.max(end, kf.t);
  }
  return end;
}
