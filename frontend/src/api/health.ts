import { API_BASE_URL, ApiError } from './client';
import type { HealthResponse } from '../types';

export async function fetchSystemHealth(): Promise<HealthResponse> {
  const targetUrl = API_BASE_URL ? `${API_BASE_URL}/api/health` : '/api/health';
  const response = await fetch(targetUrl);
  const contentType = response.headers.get('content-type') || '';

  if (contentType.includes('application/json')) {
    const data = await response.json();
    if (
      data &&
      typeof data === 'object' &&
      (data.status === 'healthy' || data.status === 'degraded') &&
      data.checks
    ) {
      return data as HealthResponse;
    }
    const detail =
      (data && typeof data.detail === 'string' && data.detail) ||
      `Health check failed with status ${response.status}`;
    throw new ApiError(response.status, detail);
  }

  throw new ApiError(response.status, `Health check failed with status ${response.status}`);
}
