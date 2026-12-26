import { apiRequest } from './client';
import type {
  Project,
  ProjectCreatePayload,
  ProjectDetail,
  ProjectListResponse,
} from '../types';

export function fetchProjects(): Promise<ProjectListResponse> {
  return apiRequest<ProjectListResponse>('/api/projects', {
    method: 'GET',
    auth: true,
  });
}

export function createProject(payload: ProjectCreatePayload): Promise<Project> {
  return apiRequest<Project>('/api/projects', {
    method: 'POST',
    auth: true,
    body: JSON.stringify(payload),
  });
}

export function fetchProjectDetail(projectId: string): Promise<ProjectDetail> {
  return apiRequest<ProjectDetail>(`/api/projects/${projectId}`, {
    method: 'GET',
    auth: true,
  });
}

export function deleteProject(projectId: string): Promise<void> {
  return apiRequest<void>(`/api/projects/${projectId}`, {
    method: 'DELETE',
    auth: true,
  });
}
