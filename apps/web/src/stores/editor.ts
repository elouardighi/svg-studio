"use client";

import { create } from "zustand";
import type { Layer, ProjectDetail, Scene, Track } from "@/lib/types";

export interface Snapshot {
  scenes: Scene[];
  selectedSceneId: string | null;
}

let lastHistoryAt = 0;

interface EditorState {
  project: ProjectDetail | null;
  scenes: Scene[];
  selectedSceneId: string | null;
  selectedLayerId: string | null;
  currentTime: number;
  playing: boolean;
  zoom: number;
  inspectorTab: string;
  leftTab: string;
  dirtySceneIds: string[];
  pendingReorder: boolean;
  history: Snapshot[];
  future: Snapshot[];
  saveState: "idle" | "saving" | "saved" | "error";

  hydrate: (project: ProjectDetail, scenes: Scene[]) => void;
  reset: () => void;
  selectScene: (id: string) => void;
  selectLayer: (id: string | null) => void;
  setCurrentTime: (t: number) => void;
  setPlaying: (playing: boolean) => void;
  togglePlaying: () => void;
  setZoom: (zoom: number) => void;
  setInspectorTab: (tab: string) => void;
  setLeftTab: (tab: string) => void;
  updateScene: (id: string, patch: Partial<Scene>, recordHistory?: boolean) => void;
  updateLayer: (sceneId: string, layerId: string, patch: Partial<Layer>) => void;
  moveLayer: (sceneId: string, layerId: string, direction: -1 | 1) => void;
  deleteLayer: (sceneId: string, layerId: string) => void;
  updateTracks: (sceneId: string, tracks: Track[]) => void;
  setScenesFromServer: (scenes: Scene[]) => void;
  reorderScenes: (from: number, to: number) => void;
  insertScene: (scene: Scene, afterIndex?: number) => void;
  removeSceneLocal: (id: string) => void;
  replaceScene: (scene: Scene) => void;
  markDirty: (id: string) => void;
  markSaved: (ids: string[]) => void;
  setPendingReorder: (v: boolean) => void;
  setSaveState: (state: EditorState["saveState"]) => void;
  pushHistory: () => void;
  maybePushHistory: () => void;
  undo: () => void;
  redo: () => void;
  setProjectTitle: (title: string) => void;
}

const clone = <T,>(value: T): T => structuredClone(value);

export const useEditor = create<EditorState>((set, get) => ({
  project: null,
  scenes: [],
  selectedSceneId: null,
  selectedLayerId: null,
  currentTime: 0,
  playing: false,
  zoom: 40,
  inspectorTab: "scene",
  leftTab: "scenes",
  dirtySceneIds: [],
  pendingReorder: false,
  history: [],
  future: [],
  saveState: "idle",

  hydrate: (project, scenes) =>
    set({
      project,
      scenes,
      selectedSceneId: scenes[0]?.id ?? null,
      selectedLayerId: null,
      currentTime: 0,
      playing: false,
      dirtySceneIds: [],
      pendingReorder: false,
      history: [],
      future: [],
      saveState: "idle",
    }),

  reset: () =>
    set({
      project: null, scenes: [], selectedSceneId: null, selectedLayerId: null,
      currentTime: 0, playing: false, dirtySceneIds: [], history: [], future: [], pendingReorder: false,
    }),

  selectScene: (id) => set({ selectedSceneId: id, selectedLayerId: null }),
  selectLayer: (id) => set({ selectedLayerId: id }),
  setCurrentTime: (t) => set({ currentTime: Math.max(0, t) }),
  setPlaying: (playing) => set({ playing }),
  togglePlaying: () => set((s) => ({ playing: !s.playing })),
  setZoom: (zoom) => set({ zoom: Math.max(12, Math.min(160, zoom)) }),
  setInspectorTab: (tab) => set({ inspectorTab: tab }),
  setLeftTab: (tab) => set({ leftTab: tab }),

  updateScene: (id, patch, _recordHistory = true) => {
    get().maybePushHistory();
    set((s) => ({
      scenes: s.scenes.map((sc) => (sc.id === id ? { ...sc, ...patch } : sc)),
      dirtySceneIds: s.dirtySceneIds.includes(id) ? s.dirtySceneIds : [...s.dirtySceneIds, id],
      saveState: "idle",
    }));
  },

  updateLayer: (sceneId, layerId, patch) => {
    get().maybePushHistory();
    set((s) => ({
      scenes: s.scenes.map((sc) => {
        if (sc.id !== sceneId) return sc;
        const layers = (sc.document?.layers || []).map((l) => (l.id === layerId ? { ...l, ...patch } : l));
        return { ...sc, document: { ...sc.document, layers } };
      }),
      dirtySceneIds: s.dirtySceneIds.includes(sceneId) ? s.dirtySceneIds : [...s.dirtySceneIds, sceneId],
      saveState: "idle",
    }));
  },

  moveLayer: (sceneId, layerId, direction) => {
    get().maybePushHistory();
    set((s) => ({
      scenes: s.scenes.map((sc) => {
        if (sc.id !== sceneId) return sc;
        const layers = [...(sc.document?.layers || [])];
        const index = layers.findIndex((l) => l.id === layerId);
        const next = index + direction;
        if (index < 0 || next < 0 || next >= layers.length) return sc;
        [layers[index], layers[next]] = [layers[next], layers[index]];
        return { ...sc, document: { ...sc.document, layers } };
      }),
      dirtySceneIds: s.dirtySceneIds.includes(sceneId) ? s.dirtySceneIds : [...s.dirtySceneIds, sceneId],
      saveState: "idle",
    }));
  },

  deleteLayer: (sceneId, layerId) => {
    get().maybePushHistory();
    set((s) => ({
      scenes: s.scenes.map((sc) =>
        sc.id === sceneId
          ? { ...sc, document: { ...sc.document, layers: (sc.document?.layers || []).filter((l) => l.id !== layerId) } }
          : sc
      ),
      selectedLayerId: null,
      dirtySceneIds: s.dirtySceneIds.includes(sceneId) ? s.dirtySceneIds : [...s.dirtySceneIds, sceneId],
      saveState: "idle",
    }));
  },

  updateTracks: (sceneId, tracks) => {
    get().maybePushHistory();
    set((s) => ({
      scenes: s.scenes.map((sc) => (sc.id === sceneId ? { ...sc, animation: { ...sc.animation, tracks } } : sc)),
      dirtySceneIds: s.dirtySceneIds.includes(sceneId) ? s.dirtySceneIds : [...s.dirtySceneIds, sceneId],
      saveState: "idle",
    }));
  },

  setScenesFromServer: (scenes) =>
    set((s) => ({
      scenes,
      selectedSceneId: scenes.some((sc) => sc.id === s.selectedSceneId) ? s.selectedSceneId : scenes[0]?.id ?? null,
      dirtySceneIds: [],
      history: [],
      future: [],
      saveState: "idle",
    })),

  reorderScenes: (from, to) =>
    set((s) => {
      if (from === to || from < 0 || to < 0 || from >= s.scenes.length || to >= s.scenes.length) return s;
      const scenes = [...s.scenes];
      const [moved] = scenes.splice(from, 1);
      scenes.splice(to, 0, moved);
      return { scenes, pendingReorder: true };
    }),

  insertScene: (scene, afterIndex) =>
    set((s) => {
      const scenes = [...s.scenes];
      const index = afterIndex === undefined ? scenes.length : Math.min(scenes.length, afterIndex + 1);
      scenes.splice(index, 0, scene);
      return { scenes, selectedSceneId: scene.id, selectedLayerId: null, saveState: "idle" };
    }),

  removeSceneLocal: (id) =>
    set((s) => {
      const scenes = s.scenes.filter((sc) => sc.id !== id);
      return {
        scenes,
        selectedSceneId: s.selectedSceneId === id ? scenes[0]?.id ?? null : s.selectedSceneId,
        selectedLayerId: null,
      };
    }),

  replaceScene: (scene) =>
    set((s) => ({
      scenes: s.scenes.map((sc) => (sc.id === scene.id ? scene : sc)),
      dirtySceneIds: s.dirtySceneIds.filter((id) => id !== scene.id),
    })),

  markDirty: (id) => set((s) => ({ dirtySceneIds: s.dirtySceneIds.includes(id) ? s.dirtySceneIds : [...s.dirtySceneIds, id] })),
  markSaved: (ids) =>
    set((s) => ({
      dirtySceneIds: s.dirtySceneIds.filter((id) => !ids.includes(id)),
      saveState: s.dirtySceneIds.filter((id) => !ids.includes(id)).length === 0 ? "saved" : "idle",
    })),
  setPendingReorder: (v) => set({ pendingReorder: v }),
  setSaveState: (state) => set({ saveState: state }),

  pushHistory: () => {
    lastHistoryAt = Date.now();
    set((s) => ({
      history: [...s.history.slice(-49), { scenes: clone(s.scenes), selectedSceneId: s.selectedSceneId }],
      future: [],
    }));
  },

  maybePushHistory: () => {
    if (Date.now() - lastHistoryAt > 700) get().pushHistory();
  },

  undo: () =>
    set((s) => {
      const prev = s.history[s.history.length - 1];
      if (!prev) return s;
      const current: Snapshot = { scenes: clone(s.scenes), selectedSceneId: s.selectedSceneId };
      const restoredIds = [...new Set([...prev.scenes.map((sc) => sc.id), ...s.scenes.map((sc) => sc.id)])];
      lastHistoryAt = Date.now();
      return {
        history: s.history.slice(0, -1),
        future: [...s.future, current],
        scenes: prev.scenes,
        selectedSceneId: prev.selectedSceneId,
        dirtySceneIds: [...new Set([...s.dirtySceneIds, ...restoredIds])],
        saveState: "idle",
      };
    }),

  redo: () =>
    set((s) => {
      const next = s.future[s.future.length - 1];
      if (!next) return s;
      const current: Snapshot = { scenes: clone(s.scenes), selectedSceneId: s.selectedSceneId };
      const restoredIds = [...new Set([...next.scenes.map((sc) => sc.id), ...s.scenes.map((sc) => sc.id)])];
      lastHistoryAt = Date.now();
      return {
        future: s.future.slice(0, -1),
        history: [...s.history, current],
        scenes: next.scenes,
        selectedSceneId: next.selectedSceneId,
        dirtySceneIds: [...new Set([...s.dirtySceneIds, ...restoredIds])],
        saveState: "idle",
      };
    }),

  setProjectTitle: (title) =>
    set((s) => (s.project ? { project: { ...s.project, title } } : s)),
}));

export function totalDuration(scenes: Scene[]): number {
  return scenes.reduce((sum, s) => sum + (s.duration || 0), 0);
}

export function locateScene(scenes: Scene[], time: number): { scene: Scene | null; index: number; local: number; start: number } {
  let acc = 0;
  for (let i = 0; i < scenes.length; i++) {
    const s = scenes[i];
    if (time < acc + s.duration || i === scenes.length - 1) {
      return { scene: s, index: i, local: Math.max(0, Math.min(s.duration, time - acc)), start: acc };
    }
    acc += s.duration;
  }
  return { scene: null, index: -1, local: 0, start: 0 };
}
