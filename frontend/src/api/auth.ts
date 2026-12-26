import { apiRequest } from './client';
import type { TokenResponse, UserProfile } from '../types';

export function registerAccount(payload: {
  email: string;
  full_name: string;
  password: string;
}): Promise<TokenResponse> {
  return apiRequest<TokenResponse>('/api/auth/register', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function loginAccount(payload: {
  email: string;
  password: string;
}): Promise<TokenResponse> {
  return apiRequest<TokenResponse>('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function fetchCurrentUser(): Promise<UserProfile> {
  return apiRequest<UserProfile>('/api/auth/me', {
    method: 'GET',
    auth: true,
  });
}
