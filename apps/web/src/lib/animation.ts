import type { Keyframe, Track } from "@/lib/types";

// Mirrors apps/api/app/services/svg/animation.py exactly, so the preview
// matches the rendered frames.

export type Easing = "linear" | "easeIn" | "easeOut" | "easeInOut" | "easeOutBack" | "easeOutQuint" | "spring" | string;

export function clamp01(v: number): number {
  return Math.max(0, Math.min(1, v));
}

export function ease(name: Easing, p: number): number {
  p = clamp01(p);
  switch (name) {
    case "linear":
      return p;
    case "easeIn":
      return p * p;
    case "easeOut":
      return 1 - (1 - p) ** 2;
    case "easeInOut":
      return p < 0.5 ? 2 * p * p : 1 - ((-2 * p + 2) ** 2) / 2;
    case "easeOutBack": {
      const c1 = 1.70158;
      const c3 = 2.70158;
      return 1 + c3 * (p - 1) ** 3 + c1 * (p - 1) ** 2;
    }
    case "easeOutQuint":
      return 1 - (1 - p) ** 5;
    case "spring":
      return 1 - Math.exp(-6 * p) * Math.cos(10 * p);
    default:
      return p;
  }
}

function hexToRgb(hex: string): [number, number, number] | null {
  const m = /^#([0-9a-f]{6})$/i.exec(hex);
  if (!m) return null;
  const n = parseInt(m[1], 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function lerpValue(a: Keyframe["value"], b: Keyframe["value"], p: number): Keyframe["value"] {
  if (typeof a === "number" && typeof b === "number") return a + (b - a) * p;
  if (Array.isArray(a) && Array.isArray(b)) return a.map((x, i) => x + ((b[i] as number) - x) * p);
  if (typeof a === "string" && typeof b === "string" && a.startsWith("#") && b.startsWith("#")) {
    const ca = hexToRgb(a);
    const cb = hexToRgb(b);
    if (ca && cb) {
      const mix = ca.map((x, i) => Math.round(x + (cb[i] - x) * p));
      return "#" + mix.map((x) => x.toString(16).padStart(2, "0")).join("");
    }
  }
  return p >= 0.5 ? b : a;
}

export function evaluateTrack(track: Track, t: number): Keyframe["value"] | null {
  const frames = track.keyframes || [];
  if (!frames.length) return null;
  if (t <= frames[0].t) return frames[0].value;
  for (let i = 0; i < frames.length - 1; i++) {
    const prev = frames[i];
    const next = frames[i + 1];
    if (prev.t <= t && t <= next.t) {
      const span = Math.max(1e-6, next.t - prev.t);
      let p = (t - prev.t) / span;
      p = ease(next.easing || "linear", p);
      return lerpValue(prev.value, next.value, p);
    }
  }
  return frames[frames.length - 1].value;
}

export type AnimState = Record<string, Record<string, Keyframe["value"]>>;

export function tracksAt(tracks: Track[] | undefined, t: number): AnimState {
  const state: AnimState = {};
  for (const track of tracks || []) {
    if (!track?.target || !track?.property) continue;
    const value = evaluateTrack(track, t);
    if (value === null || value === undefined) continue;
    state[track.target] = state[track.target] || {};
    state[track.target][track.property] = value;
  }
  return state;
}
