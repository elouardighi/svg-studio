export interface User {
  id: string;
  email: string;
  name: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface Project {
  id: string;
  title: string;
  description: string;
  story_type: string;
  style: string;
  aspect: string;
  width: number;
  height: number;
  fps: number;
  status: string;
  brief: string;
  palette: Record<string, string>;
  series_id: string | null;
  allow_cloud_ai: boolean;
  created_at: string;
  updated_at: string;
}

export interface ProjectDetail extends Project {
  plan: Record<string, unknown>;
  script: Record<string, unknown>;
  scene_count: number;
  total_duration: number;
}

export interface Layer {
  id: string;
  name: string;
  type: string;
  svg: string;
  opacity: number;
  origin: [number, number];
  locked?: boolean;
  hidden?: boolean;
}

export interface Keyframe {
  t: number;
  value: number | number[] | string;
  easing?: string;
}

export interface Track {
  target: string;
  property: string;
  keyframes: Keyframe[];
}

export interface SceneDocument {
  width: number;
  height: number;
  background: { type: string; decoration?: string; colors?: string[] };
  layers: Layer[];
  meta: Record<string, unknown> & { template?: string; defs?: string };
  duration: number;
  transition: { type: string; duration: number };
}

export interface Scene {
  id: string;
  project_id: string;
  order_index: number;
  type: string;
  title: string;
  duration: number;
  narration: string;
  on_screen_text: string;
  mood: string;
  visual_description: string;
  document: SceneDocument;
  animation: { tracks: Track[] };
  transition: { type: string; duration: number };
  status: string;
  generation_meta: Record<string, unknown>;
  updated_at: string;
}

export interface Series {
  id: string;
  title: string;
  description: string;
  palette: Record<string, string>;
  visual_identity: Record<string, unknown>;
  music_identity: Record<string, unknown>;
  continuity_rules: Record<string, unknown>;
  summary: string;
  created_at: string;
}

export interface Episode {
  id: string;
  series_id: string;
  project_id: string | null;
  title: string;
  number: number;
  summary: string;
  status: string;
  created_at: string;
}

export interface Character {
  id: string;
  name: string;
  role: string;
  description: string;
  personality: string;
  series_id: string | null;
  appearance: Record<string, string>;
  colors: Record<string, string>;
  poses: Record<string, string>;
  expressions: Record<string, string>;
  voice: Record<string, string>;
  tags: string[];
  created_at: string;
}

export interface Memory {
  id: string;
  title: string;
  happened_on: string | null;
  description: string;
  location: string;
  people: string[];
  tags: string[];
  text: string;
  media: Record<string, unknown>[];
  mood: string;
  is_private: boolean;
  created_at: string;
}

export interface Asset {
  id: string;
  kind: string;
  name: string;
  mime: string;
  size_bytes: number;
  project_id: string | null;
  meta: Record<string, unknown>;
  created_at: string;
}

export interface BrandKit {
  id: string;
  name: string;
  palette: Record<string, string>;
  fonts: Record<string, string>;
  created_at: string;
}

export interface Provider {
  id: string;
  name: string;
  kind: string;
  base_url: string;
  is_local: boolean;
  enabled: boolean;
  has_api_key: boolean;
  api_key_hint: string;
  headers: Record<string, string>;
  last_status: Record<string, unknown>;
  created_at: string;
}

export interface ProviderPreset {
  id: string;
  name: string;
  kind: string;
  base_url: string;
  is_local: boolean;
  needs_key: boolean;
  docs_url?: string;
}

export interface ModelConfig {
  id: string;
  provider_id: string;
  model_name: string;
  display_name: string;
  capabilities: Record<string, unknown>;
  context_window: number | null;
  max_output: number | null;
  enabled: boolean;
}

export interface DiscoveredModel {
  id: string;
  capabilities: Record<string, unknown>;
  context_window: number | null;
}

export interface TaskRoute {
  id: string;
  task: string;
  provider_id: string | null;
  model_name: string;
  params: Record<string, unknown>;
  fallback_provider_id: string | null;
  fallback_model: string;
}

export interface Generation {
  id: string;
  task: string;
  provider_name: string;
  model: string;
  status: string;
  prompt_tokens: number;
  completion_tokens: number;
  latency_ms: number;
  error: string;
  created_at: string;
}

export interface UsageStat {
  day: string;
  provider: string;
  model: string;
  task: string;
  requests: number;
  prompt_tokens: number;
  completion_tokens: number;
  cost_estimate: number;
}

export interface McpServer {
  id: string;
  name: string;
  transport: string;
  command: string;
  args: string[];
  url: string;
  enabled: boolean;
  permissions: Record<string, unknown>;
  last_status: Record<string, unknown>;
  created_at: string;
}

export interface McpTool {
  id: string;
  server_id: string;
  name: string;
  description: string;
  input_schema: Record<string, unknown>;
  enabled: boolean;
  requires_confirmation: boolean;
}

export interface RenderJob {
  id: string;
  project_id: string;
  status: string;
  stage: string;
  progress: number;
  format: string;
  width: number;
  height: number;
  fps: number;
  duration: number;
  output_path: string;
  output_size: number;
  error: string;
  cancel_requested: boolean;
  created_at: string;
  finished_at: string | null;
  download_url: string;
}

export interface ExportItem {
  id: string;
  render_job_id: string;
  kind: string;
  format: string;
  status: string;
  size_bytes: number;
  download_url: string;
  created_at: string;
}

export interface ApiKey {
  id: string;
  name: string;
  prefix: string;
  scopes: string[];
  last_used_at: string | null;
  revoked_at: string | null;
  created_at: string;
}

export interface Webhook {
  id: string;
  url: string;
  events: string[];
  enabled: boolean;
  created_at: string;
}

export interface StoryResult {
  project_id: string;
  plan: Record<string, unknown>;
  engine: string;
  provider: string;
  model: string;
  warnings: string[];
}

export interface TemplateInfo {
  type: string;
  label: string;
}

export interface Capabilities {
  rasterizer: { ok: boolean; error?: string };
  ffmpeg: boolean;
  ffprobe: boolean;
  mcp: boolean;
  tts: string[];
  render_formats: string[];
  max_upload_mb: number;
}
