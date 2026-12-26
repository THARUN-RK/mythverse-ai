import { apiRequest } from './client';
import type {
  ApiSettingsResponse,
  CostMonitoringResponse,
  ProjectMediaResponse,
  VideoGeneratePayload,
  VideoJob,
  VideoJobListResponse,
} from '../types';

export function generateVideoClip(payload: VideoGeneratePayload): Promise<VideoJob> {
  return apiRequest<VideoJob>('/api/video/generate', {
    method: 'POST',
    auth: true,
    body: JSON.stringify(payload),
  });
}

export function fetchProjectVideoJobs(projectId: string): Promise<VideoJobListResponse> {
  return apiRequest<VideoJobListResponse>(`/api/video/projects/${projectId}/jobs`, {
    method: 'GET',
    auth: true,
  });
}

export function pollVideoJob(jobId: string): Promise<VideoJob> {
  return apiRequest<VideoJob>(`/api/video/jobs/${jobId}`, {
    method: 'GET',
    auth: true,
  });
}

export function retryVideoJob(jobId: string): Promise<VideoJob> {
  return apiRequest<VideoJob>(`/api/video/jobs/${jobId}/retry`, {
    method: 'POST',
    auth: true,
  });
}

export function cancelVideoJob(jobId: string): Promise<VideoJob> {
  return apiRequest<VideoJob>(`/api/video/jobs/${jobId}/cancel`, {
    method: 'POST',
    auth: true,
  });
}

export function fetchProjectMedia(projectId: string): Promise<ProjectMediaResponse> {
  return apiRequest<ProjectMediaResponse>(`/api/media/${projectId}`, {
    method: 'GET',
    auth: true,
  });
}

export function fetchCostMonitoring(): Promise<CostMonitoringResponse> {
  return apiRequest<CostMonitoringResponse>('/api/cost', {
    method: 'GET',
    auth: true,
  });
}

export function fetchApiSettings(): Promise<ApiSettingsResponse> {
  return apiRequest<ApiSettingsResponse>('/api/settings/providers', {
    method: 'GET',
    auth: true,
  });
}
