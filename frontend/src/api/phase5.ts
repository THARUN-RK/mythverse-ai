import { apiRequest } from './client';
import type {
  GeneratedVideoItem,
  ProjectAnalyticsResponse,
  PublishingJobItem,
  PublishingOverviewResponse,
  QAReportResponse,
  YouTubeConnectionStatus,
  YouTubeConnectResponse,
} from '../types';

export function runVideoQA(
  projectId: string,
  videoId: string,
  includeAiEditorialCheck = false
): Promise<QAReportResponse> {
  return apiRequest<QAReportResponse>(`/api/publishing/${projectId}/videos/${videoId}/qa`, {
    method: 'POST',
    auth: true,
    body: JSON.stringify({ include_ai_editorial_check: includeAiEditorialCheck }),
  });
}

export function approveVideo(
  projectId: string,
  videoId: string,
  payload: {
    approved: boolean;
    reviewer_notes?: string;
    override_qa_warnings?: boolean;
  }
): Promise<GeneratedVideoItem> {
  return apiRequest<GeneratedVideoItem>(`/api/publishing/${projectId}/videos/${videoId}/approve`, {
    method: 'POST',
    auth: true,
    body: JSON.stringify(payload),
  });
}

export function fetchYouTubeStatus(): Promise<YouTubeConnectionStatus> {
  return apiRequest<YouTubeConnectionStatus>('/api/publishing/youtube/status', {
    method: 'GET',
    auth: true,
  });
}

export function connectYouTube(payload: {
  authorization_code?: string;
  state_token?: string;
  redirect_uri?: string;
}): Promise<YouTubeConnectResponse> {
  return apiRequest<YouTubeConnectResponse>('/api/publishing/youtube/connect', {
    method: 'POST',
    auth: true,
    body: JSON.stringify(payload),
  });
}

export function disconnectYouTube(): Promise<YouTubeConnectionStatus> {
  return apiRequest<YouTubeConnectionStatus>('/api/publishing/youtube/connect', {
    method: 'DELETE',
    auth: true,
  });
}

export function uploadToYouTube(payload: {
  project_id: string;
  video_id: string;
  title: string;
  description: string;
  tags: string[];
  privacy_status: 'private' | 'unlisted' | 'public';
  category_id?: string;
}): Promise<PublishingJobItem> {
  return apiRequest<PublishingJobItem>('/api/publishing/youtube/upload', {
    method: 'POST',
    auth: true,
    body: JSON.stringify(payload),
  });
}

export function fetchProjectPublishing(projectId: string): Promise<PublishingOverviewResponse> {
  return apiRequest<PublishingOverviewResponse>(`/api/publishing/${projectId}`, {
    method: 'GET',
    auth: true,
  });
}

export function fetchProjectAnalytics(
  projectId: string,
  syncYoutube = false
): Promise<ProjectAnalyticsResponse> {
  const qs = syncYoutube ? '?sync_youtube=true' : '';
  return apiRequest<ProjectAnalyticsResponse>(`/api/analytics/${projectId}${qs}`, {
    method: 'GET',
    auth: true,
  });
}
