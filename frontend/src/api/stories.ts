import { apiRequest } from './client';
import type {
  CharacterItem,
  CharacterListResponse,
  ProjectStoriesResponse,
  SceneAndCharacterGenerationResponse,
  SceneItem,
  SceneListResponse,
  SourceClassification,
  Story,
  StorySource,
} from '../types';

export function generateStoryWithAgents(payload: {
  project_id: string;
  custom_instructions?: string;
  use_web_grounding?: boolean;
}): Promise<Story> {
  return apiRequest<Story>('/api/stories/generate', {
    method: 'POST',
    auth: true,
    body: JSON.stringify(payload),
  });
}

export function createManualStory(payload: {
  project_id: string;
  title: string;
  logline?: string;
  screenplay_markdown: string;
  moral_takeaway?: string;
  language?: string;
  sources: {
    source_title: string;
    classification: SourceClassification;
    citation_reference?: string;
    source_url?: string;
    excerpt_summary: string;
  }[];
}): Promise<Story> {
  return apiRequest<Story>('/api/stories', {
    method: 'POST',
    auth: true,
    body: JSON.stringify(payload),
  });
}

export function fetchProjectStories(projectId: string): Promise<ProjectStoriesResponse> {
  return apiRequest<ProjectStoriesResponse>(`/api/stories/project/${projectId}`, {
    method: 'GET',
    auth: true,
  });
}

export function updateStory(
  storyId: string,
  payload: {
    title?: string;
    logline?: string;
    screenplay_markdown?: string;
    moral_takeaway?: string;
  }
): Promise<Story> {
  return apiRequest<Story>(`/api/stories/${storyId}`, {
    method: 'PATCH',
    auth: true,
    body: JSON.stringify(payload),
  });
}

export function approveStory(storyId: string, approved: boolean): Promise<Story> {
  return apiRequest<Story>(`/api/stories/${storyId}/approve`, {
    method: 'POST',
    auth: true,
    body: JSON.stringify({ approved }),
  });
}

export function addStorySource(
  storyId: string,
  payload: {
    source_title: string;
    classification: SourceClassification;
    citation_reference?: string;
    source_url?: string;
    excerpt_summary: string;
  }
): Promise<StorySource> {
  return apiRequest<StorySource>(`/api/stories/${storyId}/sources`, {
    method: 'POST',
    auth: true,
    body: JSON.stringify(payload),
  });
}

export function generateScenesAndCharacters(payload: {
  project_id: string;
  story_id?: string;
  require_approved_story?: boolean;
}): Promise<SceneAndCharacterGenerationResponse> {
  return apiRequest<SceneAndCharacterGenerationResponse>('/api/scenes/generate', {
    method: 'POST',
    auth: true,
    body: JSON.stringify(payload),
  });
}

export function fetchProjectScenes(projectId: string): Promise<SceneListResponse> {
  return apiRequest<SceneListResponse>(`/api/scenes/${projectId}`, {
    method: 'GET',
    auth: true,
  });
}

export function updateScene(
  sceneId: string,
  payload: {
    title?: string;
    setting_description?: string;
    narration_text?: string;
    visual_prompt?: string;
    camera_direction?: string;
    duration_seconds?: number;
  }
): Promise<SceneItem> {
  return apiRequest<SceneItem>(`/api/scenes/item/${sceneId}`, {
    method: 'PATCH',
    auth: true,
    body: JSON.stringify(payload),
  });
}

export function generateSceneReferenceImage(sceneId: string): Promise<SceneItem> {
  return apiRequest<SceneItem>(`/api/scenes/item/${sceneId}/reference-image`, {
    method: 'POST',
    auth: true,
  });
}

export function fetchProjectCharacters(projectId: string): Promise<CharacterListResponse> {
  return apiRequest<CharacterListResponse>(`/api/characters/${projectId}`, {
    method: 'GET',
    auth: true,
  });
}

export function createCharacter(payload: {
  project_id: string;
  name: string;
  role_in_story?: string;
  canonical_description: string;
  visual_style_prompt: string;
  attire_and_iconography?: string;
  voice_profile?: string;
}): Promise<CharacterItem> {
  return apiRequest<CharacterItem>('/api/characters', {
    method: 'POST',
    auth: true,
    body: JSON.stringify(payload),
  });
}

export function generateCharacterReferenceImage(characterId: string): Promise<CharacterItem> {
  return apiRequest<CharacterItem>(`/api/characters/item/${characterId}/reference-image`, {
    method: 'POST',
    auth: true,
  });
}
