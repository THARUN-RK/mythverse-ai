import { apiRequest } from './client';
import type {
  GeneratedVideoItem,
  NarrationItem,
  NarrationListResponse,
  RenderOverviewResponse,
  SubtitleItem,
  SupportedLanguage,
  TranslationGenerateResponse,
  TranslationOverviewResponse,
} from '../types';

export function generateTranslations(payload: {
  project_id: string;
  story_id?: string;
  target_languages: SupportedLanguage[];
}): Promise<TranslationGenerateResponse> {
  return apiRequest<TranslationGenerateResponse>('/api/translation/generate', {
    method: 'POST',
    auth: true,
    body: JSON.stringify(payload),
  });
}

export function saveManualSubtitle(payload: {
  project_id: string;
  language: SupportedLanguage;
  format?: 'srt' | 'vtt';
  content: string;
}): Promise<SubtitleItem> {
  return apiRequest<SubtitleItem>('/api/translation/subtitles', {
    method: 'POST',
    auth: true,
    body: JSON.stringify(payload),
  });
}

export function fetchProjectTranslations(projectId: string): Promise<TranslationOverviewResponse> {
  return apiRequest<TranslationOverviewResponse>(`/api/translation/${projectId}`, {
    method: 'GET',
    auth: true,
  });
}

export function generateVoiceNarration(payload: {
  project_id: string;
  language: SupportedLanguage;
  voice_name: string;
  style_hint: string;
  scene_id?: string;
  custom_text?: string;
}): Promise<NarrationItem> {
  return apiRequest<NarrationItem>('/api/voice/generate', {
    method: 'POST',
    auth: true,
    body: JSON.stringify(payload),
  });
}

export function fetchProjectNarrations(projectId: string): Promise<NarrationListResponse> {
  return apiRequest<NarrationListResponse>(`/api/voice/${projectId}`, {
    method: 'GET',
    auth: true,
  });
}

export function renderProjectVideo(
  projectId: string,
  payload: {
    language: SupportedLanguage;
    include_subtitles: boolean;
    bgm_volume: number;
  }
): Promise<GeneratedVideoItem> {
  return apiRequest<GeneratedVideoItem>(`/api/render/${projectId}`, {
    method: 'POST',
    auth: true,
    body: JSON.stringify(payload),
  });
}

export function fetchProjectRenders(projectId: string): Promise<RenderOverviewResponse> {
  return apiRequest<RenderOverviewResponse>(`/api/render/${projectId}`, {
    method: 'GET',
    auth: true,
  });
}
