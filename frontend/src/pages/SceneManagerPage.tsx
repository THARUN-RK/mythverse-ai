import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Clapperboard, ImagePlus, Loader2, Save, Sparkles } from 'lucide-react';
import { ApiError, resolveMediaUrl } from '../api/client';
import { fetchProjects } from '../api/projects';
import {
  fetchProjectScenes,
  generateSceneReferenceImage,
  generateScenesAndCharacters,
  updateScene,
} from '../api/stories';
import { AppShell } from '../components/layout/AppShell';
import type { Project, SceneItem } from '../types';

export function SceneManagerPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState('');
  const [scenes, setScenes] = useState<SceneItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [savingId, setSavingId] = useState<string | null>(null);
  const [imageBusyId, setImageBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const reloadScenes = useCallback(async (projectId: string) => {
    if (!projectId) return;
    const res = await fetchProjectScenes(projectId);
    setScenes(res.scenes);
  }, []);

  useEffect(() => {
    let active = true;
    fetchProjects()
      .then((res) => {
        if (!active) return;
        setProjects(res.projects);
        if (res.projects.length > 0) {
          setSelectedProjectId(res.projects[0].id);
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!selectedProjectId) return;
    let active = true;
    fetchProjectScenes(selectedProjectId)
      .then((res) => {
        if (active) setScenes(res.scenes);
      })
      .catch(() => null);
    return () => {
      active = false;
    };
  }, [selectedProjectId]);

  const handleBreakdown = async () => {
    if (!selectedProjectId) return;
    setError(null);
    setNotice(null);
    setGenerating(true);
    try {
      const res = await generateScenesAndCharacters({
        project_id: selectedProjectId,
        require_approved_story: true,
      });
      setScenes(res.scenes);
      setNotice(
        `Generated ${res.scenes.length} scenes and ${res.characters.length} character profiles from the approved script.`
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Scene breakdown failed.');
    } finally {
      setGenerating(false);
    }
  };

  const handleSceneChange = (sceneId: string, field: keyof SceneItem, value: string | number) => {
    setScenes((prev) =>
      prev.map((s) => (s.id === sceneId ? { ...s, [field]: value } : s))
    );
  };

  const handleSaveScene = async (scene: SceneItem) => {
    setError(null);
    setSavingId(scene.id);
    try {
      await updateScene(scene.id, {
        title: scene.title,
        setting_description: scene.setting_description,
        narration_text: scene.narration_text,
        visual_prompt: scene.visual_prompt,
        camera_direction: scene.camera_direction ?? undefined,
        duration_seconds: scene.duration_seconds,
      });
      setNotice(`Saved Scene ${scene.scene_number}.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Failed to update scene.');
    } finally {
      setSavingId(null);
    }
  };

  const handleGenerateReferenceImage = async (sceneId: string) => {
    setError(null);
    setImageBusyId(sceneId);
    try {
      await generateSceneReferenceImage(sceneId);
      if (selectedProjectId) await reloadScenes(selectedProjectId);
      setNotice('Generated scene reference image in Cloud Storage.');
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Reference image generation unavailable.');
    } finally {
      setImageBusyId(null);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#e7c868]">
              LangGraph Scene & Image Pipeline
            </p>
            <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#f5f2eb] mt-1">
              Scene Manager
            </h1>
            <p className="text-sm text-slate-400 mt-1">
              Decompose approved screenplays into timed 4–8s cinematic beats, edit Veo visual prompts, and generate scene reference frames.
            </p>
          </div>

          {projects.length > 0 && (
            <div className="flex flex-wrap items-center gap-3">
              <select
                value={selectedProjectId}
                onChange={(e) => setSelectedProjectId(e.target.value)}
                className="rounded-lg bg-[#0b1120] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title}
                  </option>
                ))}
              </select>

              <button
                type="button"
                disabled={generating}
                onClick={handleBreakdown}
                className="gold-action-btn inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs cursor-pointer"
              >
                {generating ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    Breaking Down Scenes...
                  </>
                ) : (
                  <>
                    <Sparkles className="h-3.5 w-3.5" />
                    Generate Scenes & Characters
                  </>
                )}
              </button>
            </div>
          )}
        </div>

        {error && (
          <div role="alert" className="rounded-xl bg-rose-950/45 border border-rose-500/40 p-4 text-xs text-rose-200">
            {error}{' '}
            {error.includes('approved') && (
              <Link to="/studio/scripts" className="underline text-[#e7c868]">
                Approve Screenplay in Script Editor
              </Link>
            )}
          </div>
        )}
        {notice && (
          <div className="rounded-xl bg-emerald-950/40 border border-emerald-500/35 p-4 text-xs text-emerald-200">
            {notice}
          </div>
        )}

        {loading ? (
          <div className="surface-panel rounded-xl p-8 text-center text-sm text-slate-400">
            Loading scenes...
          </div>
        ) : scenes.length === 0 ? (
          <div className="surface-panel-gold rounded-xl p-10 text-center space-y-3">
            <Clapperboard className="h-7 w-7 text-[#e7c868] mx-auto" />
            <p className="text-sm text-slate-300">
              No scenes generated for this project yet. Approve a script in{' '}
              <Link to="/studio/scripts" className="underline text-[#e7c868]">
                Script Editor
              </Link>{' '}
              and click <strong>Generate Scenes & Characters</strong>.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {scenes.map((scene) => (
              <div key={scene.id} className="surface-panel rounded-2xl p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-slate-800/80">
                  <div className="flex items-center gap-3">
                    <span className="text-xs font-mono-code px-2.5 py-1 rounded bg-[#d4af37]/15 text-[#e7c868] border border-[#d4af37]/35">
                      Scene {scene.scene_number}
                    </span>
                    <input
                      type="text"
                      value={scene.title}
                      onChange={(e) => handleSceneChange(scene.id, 'title', e.target.value)}
                      className="bg-transparent border-b border-transparent focus:border-[#d4af37]/60 text-base font-semibold text-[#f5f2eb] focus:outline-none"
                    />
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={imageBusyId === scene.id}
                      onClick={() => handleGenerateReferenceImage(scene.id)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs border border-slate-700 text-slate-200 hover:bg-slate-800 cursor-pointer"
                    >
                      <ImagePlus className="h-3.5 w-3.5 text-[#e7c868]" />
                      {imageBusyId === scene.id ? 'Generating...' : 'Reference Image'}
                    </button>

                    <button
                      type="button"
                      disabled={savingId === scene.id}
                      onClick={() => handleSaveScene(scene)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs bg-[#d4af37]/20 text-[#e7c868] border border-[#d4af37]/40 hover:bg-[#d4af37]/30 cursor-pointer"
                    >
                      <Save className="h-3.5 w-3.5" />
                      {savingId === scene.id ? 'Saving...' : 'Save'}
                    </button>
                  </div>
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                  <div className="space-y-3 lg:col-span-2">
                    <div>
                      <label className="block text-[11px] text-slate-400 mb-1">Narration Line</label>
                      <textarea
                        rows={2}
                        value={scene.narration_text}
                        onChange={(e) => handleSceneChange(scene.id, 'narration_text', e.target.value)}
                        className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] text-slate-400 mb-1">Veo Visual Prompt</label>
                      <textarea
                        rows={2}
                        value={scene.visual_prompt}
                        onChange={(e) => handleSceneChange(scene.id, 'visual_prompt', e.target.value)}
                        className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                      />
                    </div>
                  </div>

                  <div className="space-y-3">
                    <div>
                      <label className="block text-[11px] text-slate-400 mb-1">Camera Direction</label>
                      <input
                        type="text"
                        value={scene.camera_direction ?? ''}
                        onChange={(e) => handleSceneChange(scene.id, 'camera_direction', e.target.value)}
                        className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] text-slate-400 mb-1">Duration (4–8s)</label>
                      <input
                        type="number"
                        min={4}
                        max={8}
                        value={scene.duration_seconds}
                        onChange={(e) =>
                          handleSceneChange(scene.id, 'duration_seconds', Number(e.target.value))
                        }
                        className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs font-mono-code text-[#f5f2eb]"
                      />
                    </div>
                    {scene.signed_reference_image_url && (
                      <img
                        src={resolveMediaUrl(scene.signed_reference_image_url)}
                        alt={scene.title}
                        className="rounded-lg border border-slate-800 w-full h-28 object-cover"
                      />
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
