import { apiRequest } from './client';
import type { HealthResponse } from '../types';

export function fetchSystemHealth(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>('/api/health');
}
