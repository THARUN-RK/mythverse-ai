export type UserRole = 'creator' | 'reviewer' | 'admin';

export type TopicCategory =
  | 'mahabharata'
  | 'ramayana'
  | 'lord_shiva'
  | 'lord_vishnu'
  | 'bhagavad_gita'
  | 'indian_mythology'
  | 'forgotten_indian_legends'
  | 'mythological_moral_stories';

export type SupportedLanguage = 'en' | 'hi' | 'kn';

export type VideoFormat = 'youtube_shorts_9_16' | 'youtube_long_16_9';

export type ProjectStatus =
  | 'draft'
  | 'researching'
  | 'scripting'
  | 'visual_prep'
  | 'generating_video'
  | 'editing'
  | 'qa_review'
  | 'approved'
  | 'published'
  | 'failed';

export type VideoJobStatus =
  | 'queued'
  | 'dispatched'
  | 'running'
  | 'polling'
  | 'succeeded'
  | 'failed'
  | 'cancelled';

export type SourceClassification =
  | 'primary_scripture'
  | 'traditional_interpretation'
  | 'regional_retelling'
  | 'scholarly_interpretation'
  | 'creative_fictional_addition';

export type StoryApprovalStatus = 'pending_review' | 'approved' | 'needs_revision';

export interface IntegrationReadiness {
  postgres: boolean;
  google_cloud_project: boolean;
  gemini_api: boolean;
  gcs_bucket: boolean;
  cloud_tasks: boolean;
  veo_ready: boolean;
  youtube_oauth?: boolean;
}

export interface HealthResponse {
  status: 'healthy' | 'degraded';
  service: string;
  environment: string;
  phase: number;
  database: 'connected' | 'disconnected';
  veo_model_id: string;
  checks: IntegrationReadiness;
  timestamp: string;
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: UserProfile;
}

export interface ProjectCounts {
  stories: number;
  story_sources: number;
  scenes: number;
  characters: number;
  video_jobs: number;
  generated_videos: number;
  narrations: number;
  subtitles: number;
  publishing_jobs: number;
}

export interface Project {
  id: string;
  owner_id: string;
  title: string;
  topic_category: TopicCategory;
  topic_query: string;
  description: string | null;
  primary_language: SupportedLanguage;
  target_languages: SupportedLanguage[];
  video_format: VideoFormat;
  target_duration_seconds: number;
  status: ProjectStatus;
  current_step: number;
  cost_limit_usd: string;
  estimated_cost_usd: string;
  created_at: string;
  updated_at: string;
}

export interface ProjectDetail extends Project {
  counts: ProjectCounts;
}

export interface DashboardSummary {
  total_projects: number;
  active_projects: number;
  total_video_jobs: number;
  total_estimated_cost_usd: string;
}

export interface ProjectListResponse {
  summary: DashboardSummary;
  projects: Project[];
}

export interface ProjectCreatePayload {
  title: string;
  topic_category: TopicCategory;
  topic_query: string;
  description?: string;
  primary_language: SupportedLanguage;
  target_languages: SupportedLanguage[];
  video_format: VideoFormat;
  target_duration_seconds: number;
  cost_limit_usd: number;
}

export interface StorySource {
  id: string;
  project_id: string;
  story_id: string | null;
  source_title: string;
  classification: SourceClassification;
  citation_reference: string | null;
  source_url: string | null;
  excerpt_summary: string;
  confidence_score: number | null;
  created_at: string;
}

export interface Story {
  id: string;
  project_id: string;
  version: number;
  language: string;
  title: string;
  logline: string | null;
  screenplay_markdown: string;
  moral_takeaway: string | null;
  accuracy_review_status: StoryApprovalStatus;
  is_approved_for_video: boolean;
  approved_at: string | null;
  created_at: string;
  updated_at: string;
  sources: StorySource[];
}

export interface ProjectStoriesResponse {
  project_id: string;
  stories: Story[];
  sources: StorySource[];
}

export interface SceneItem {
  id: string;
  project_id: string;
  story_id: string | null;
  scene_number: number;
  title: string;
  setting_description: string;
  narration_text: string;
  visual_prompt: string;
  camera_direction: string | null;
  duration_seconds: number;
  reference_image_gcs_uri: string | null;
  signed_reference_image_url: string | null;
  created_at: string;
  updated_at: string;
}

export interface SceneListResponse {
  project_id: string;
  scenes: SceneItem[];
}

export interface CharacterReferenceItem {
  id: string;
  character_id: string;
  reference_type: string;
  prompt_used: string | null;
  gcs_uri: string;
  signed_url: string | null;
  created_at: string;
}

export interface CharacterItem {
  id: string;
  project_id: string;
  name: string;
  role_in_story: string | null;
  canonical_description: string;
  visual_style_prompt: string;
  attire_and_iconography: string | null;
  voice_profile: string | null;
  references: CharacterReferenceItem[];
  created_at: string;
  updated_at: string;
}

export interface CharacterListResponse {
  project_id: string;
  characters: CharacterItem[];
}

export interface SceneAndCharacterGenerationResponse {
  project_id: string;
  story_id: string;
  characters: CharacterItem[];
  scenes: SceneItem[];
}

export interface VideoGeneratePayload {
  project_id: string;
  scene_id?: string | null;
  prompt: string;
  model_id?: string;
  duration_seconds: number;
  negative_prompt?: string;
  max_attempts?: number;
  timeout_seconds?: number;
}

export interface VideoJob {
  id: string;
  project_id: string;
  scene_id: string | null;
  idempotency_key: string;
  provider: string;
  model_id: string;
  prompt: string;
  veo_operation_id: string | null;
  cloud_task_name: string | null;
  generation_status: VideoJobStatus;
  attempt_count: number;
  max_attempts: number;
  timeout_seconds: number;
  output_gcs_uri: string | null;
  signed_video_url: string | null;
  error_message: string | null;
  generation_cost_estimate: string;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface VideoJobListResponse {
  project_id: string;
  jobs: VideoJob[];
}

export interface MediaAssetItem {
  id: string;
  media_kind: string;
  title: string;
  language: string;
  aspect_ratio: string | null;
  video_type: string | null;
  qa_status: string | null;
  gcs_uri: string;
  signed_url: string | null;
  created_at: string;
}

export interface SubtitleItem {
  id: string;
  project_id: string;
  language: string;
  format: string;
  content: string | null;
  gcs_uri: string | null;
  signed_url: string | null;
  created_at: string;
  updated_at: string;
}

export interface TranslationOverviewResponse {
  project_id: string;
  stories: Story[];
  subtitles: SubtitleItem[];
}

export interface TranslationGenerateResponse {
  project_id: string;
  translated_stories: Story[];
  subtitles: SubtitleItem[];
}

export interface NarrationItem {
  id: string;
  project_id: string;
  scene_id: string | null;
  language: string;
  voice_name: string;
  script_text: string;
  duration_seconds: number | null;
  gcs_uri: string | null;
  signed_audio_url: string | null;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface NarrationListResponse {
  project_id: string;
  narrations: NarrationItem[];
}

export interface GeneratedVideoItem {
  id: string;
  project_id: string;
  video_job_id: string | null;
  language: string;
  video_type: 'scene_clip' | 'final_render';
  aspect_ratio: string;
  duration_seconds: number | null;
  resolution: string | null;
  gcs_uri: string;
  signed_video_url: string | null;
  qa_status: 'pending' | 'passed' | 'flagged';
  qa_report: Record<string, unknown> | null;
  user_approved: boolean;
  approved_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface RenderOverviewResponse {
  project_id: string;
  ffmpeg_available: boolean;
  videos: GeneratedVideoItem[];
}

export interface ProjectMediaResponse {
  project_id: string;
  gcs_bucket_configured: boolean;
  items: MediaAssetItem[];
}

export interface UsageRecordItem {
  id: string;
  project_id: string;
  service_name: string;
  operation_type: string;
  model_id: string | null;
  units: string;
  unit_label: string;
  estimated_cost_usd: string;
  created_at: string;
}

export interface ProjectCostBreakdown {
  project_id: string;
  project_title: string;
  cost_limit_usd: string;
  estimated_cost_usd: string;
  remaining_budget_usd: string;
}

export interface CostMonitoringResponse {
  total_estimated_cost_usd: string;
  total_cost_limit_usd: string;
  projects: ProjectCostBreakdown[];
  records: UsageRecordItem[];
}

export interface ApiSettingsResponse {
  gcp_project_id_configured: boolean;
  gcp_region: string;
  gcs_bucket_configured: boolean;
  cloud_tasks_queue: string;
  cloud_run_worker_configured: boolean;
  active_veo_model_id: string;
  supported_veo_models: string[];
  veo_cost_estimate_per_clip_usd: number;
  default_project_cost_limit_usd: number;
  readiness: {
    google_cloud_project: boolean;
    gcs_bucket: boolean;
    cloud_tasks: boolean;
    gemini_api: boolean;
    veo_ready: boolean;
    youtube_oauth?: boolean;
  };
}

export interface QACheckItem {
  check_name: string;
  passed: boolean;
  severity: 'critical' | 'warning' | 'info';
  detail: string;
}

export interface QAReportResponse {
  video_id: string;
  project_id: string;
  qa_status: 'pending' | 'passed' | 'flagged';
  passed_critical_checks: boolean;
  checks: QACheckItem[];
  editorial_audit_status: string;
  editorial_audit: {
    scriptural_faithfulness_score?: number;
    narrative_coherence_score?: number;
    youtube_policy_safe?: boolean;
    summary?: string;
    warnings?: string[];
    recommendations?: string[];
  } | null;
  checked_at: string;
}

export interface YouTubeConnectionStatus {
  youtube_oauth_configured: boolean;
  connected: boolean;
  channel_id: string | null;
  channel_title: string | null;
  channel_handle: string | null;
  scopes: string[];
  connected_at: string | null;
}

export interface YouTubeConnectResponse {
  action: 'authorize_redirect' | 'connected';
  authorization_url: string | null;
  state_token: string | null;
  connection: YouTubeConnectionStatus;
}

export interface PublishingJobItem {
  id: string;
  project_id: string;
  generated_video_id: string | null;
  platform: string;
  language: string;
  title: string;
  description: string | null;
  tags: string[] | null;
  privacy_status: 'private' | 'unlisted' | 'public' | string;
  status: 'queued' | 'uploading' | 'published' | 'failed';
  external_video_id: string | null;
  external_url: string | null;
  error_message: string | null;
  published_at: string | null;
  analytics_views: number;
  analytics_likes: number;
  analytics_comments: number;
  analytics_synced_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PublishingOverviewResponse {
  project_id: string;
  youtube_connection: YouTubeConnectionStatus;
  jobs: PublishingJobItem[];
}

export interface ProjectAnalyticsResponse {
  project_id: string;
  project_title: string;
  topic_category: TopicCategory;
  video_format: VideoFormat;
  estimated_cost_usd: string;
  cost_limit_usd: string;
  pipeline: {
    current_step: number;
    total_steps: number;
    completion_percentage: number;
    project_status: ProjectStatus;
    stories_count: number;
    approved_stories_count: number;
    sources_count: number;
    characters_count: number;
    scenes_count: number;
    total_scene_duration_seconds: number;
  };
  source_breakdown: { classification: SourceClassification; count: number }[];
  video_jobs: {
    total_jobs: number;
    succeeded_jobs: number;
    failed_jobs: number;
    active_jobs: number;
    total_retries: number;
    success_rate_percentage: number;
    avg_generation_seconds: number | null;
  };
  multilingual: {
    target_languages: SupportedLanguage[];
    story_languages: string[];
    subtitle_languages: string[];
    narration_languages: string[];
    render_languages: string[];
  };
  qa_passed_videos: number;
  qa_flagged_videos: number;
  user_approved_videos: number;
  cost_by_service: {
    service_name: string;
    operation_count: number;
    total_cost_usd: string;
  }[];
  youtube: {
    published_videos_count: number;
    total_views: number;
    total_likes: number;
    total_comments: number;
    live_sync_attempted: boolean;
    live_sync_status: string;
    videos: PublishingJobItem[];
  };
}

export const TOPIC_LABELS: Record<TopicCategory, string> = {
  mahabharata: 'Mahabharata',
  ramayana: 'Ramayana',
  lord_shiva: 'Lord Shiva',
  lord_vishnu: 'Lord Vishnu',
  bhagavad_gita: 'Bhagavad Gita',
  indian_mythology: 'Indian Mythology',
  forgotten_indian_legends: 'Forgotten Indian Legends',
  mythological_moral_stories: 'Mythological Moral Stories',
};

export const LANGUAGE_LABELS: Record<SupportedLanguage, string> = {
  en: 'English',
  hi: 'Hindi (हिन्दी)',
  kn: 'Kannada (ಕನ್ನಡ)',
};

export const FORMAT_LABELS: Record<VideoFormat, string> = {
  youtube_shorts_9_16: 'YouTube Shorts (9:16)',
  youtube_long_16_9: 'YouTube Long (16:9)',
};

export const SOURCE_CLASSIFICATION_LABELS: Record<SourceClassification, string> = {
  primary_scripture: 'Primary Scripture',
  traditional_interpretation: 'Traditional Interpretation',
  regional_retelling: 'Regional Retelling',
  scholarly_interpretation: 'Scholarly Interpretation',
  creative_fictional_addition: 'Creative Fictional Addition',
};
