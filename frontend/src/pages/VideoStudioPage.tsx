import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  Film,
  Loader2,
  Play,
  RefreshCw,
  RotateCcw,
  XCircle,
} from 'lucide-react';
import { ApiError, resolveMediaUrl } from '../api/client';
import { fetchProjects } from '../api/projects';
import {
  cancelVideoJob,
  fetchApiSettings,
  fetchProjectMedia,
  fetchProjectVideoJobs,
  generateVideoClip,
  pollVideoJob,
  retryVideoJob,
} from '../api/video';
import { AppShell } from '../components/layout/AppShell';
import type {
  ApiSettingsResponse,
  MediaAssetItem,
  Project,
  VideoJob,
  VideoJobStatus,
} from '../types';

const ACTIVE_STATUSES = new Set<VideoJobStatus>(['queued', 'dispatched', 'running', 'polling']);

const STATUS_BADGE: Record<VideoJobStatus, string> = {
  queued: 'bg-slate-900 text-slate-300 border-slate-700',
  dispatched: 'bg-sky-950/60 text-sky-300 border-sky-500/40',
  running: 'bg-amber-950/60 text-amber-300 border-amber-500/40',
  polling: 'bg-amber-950/60 text-amber-300 border-amber-500/40',
  succeeded: 'bg-emerald-950/60 text-emerald-300 border-emerald-500/40',
  failed: 'bg-rose-950/60 text-rose-300 border-rose-500/40',
  cancelled: 'bg-slate-900 text-slate-400 border-slate-700',
};

export function VideoStudioPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string>('');
  const [settings, setSettings] = useState<ApiSettingsResponse | null>(null);
  const [jobs, setJobs] = useState<VideoJob[]>([]);
  const [mediaItems, setMediaItems] = useState<MediaAssetItem[]>([]);
  const [loading, setLoading] = useState(true);

  const [prompt, setPrompt] = useState('');
  const [modelId, setModelId] = useState('veo-3.1-fast-generate-001');
  const [durationSeconds, setDurationSeconds] = useState(6);
  const [negativePrompt, setNegativePrompt] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refreshProjectData = useCallback(async (projectId: string) => {
    if (!projectId) return;
    const [jobsRes, mediaRes] = await Promise.all([
      fetchProjectVideoJobs(projectId),
      fetchProjectMedia(projectId),
    ]);
    setJobs(jobsRes.jobs);
    setMediaItems(mediaRes.items);
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([fetchProjects(), fetchApiSettings()])
      .then(([projRes, cfgRes]) => {
        if (!active) return;
        setProjects(projRes.projects);
        setSettings(cfgRes);
        setModelId(cfgRes.active_veo_model_id);
        if (projRes.projects.length > 0) {
          setSelectedProjectId(projRes.projects[0].id);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof ApiError ? err.detail : 'Unable to load Video Studio configuration.');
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
    Promise.all([
      fetchProjectVideoJobs(selectedProjectId),
      fetchProjectMedia(selectedProjectId),
    ])
      .then(([jobsRes, mediaRes]) => {
        if (!active) return;
        setJobs(jobsRes.jobs);
        setMediaItems(mediaRes.items);
      })
      .catch(() => {
        // Keep current screen clean if project list changed
      });
    return () => {
      active = false;
    };
  }, [selectedProjectId]);

  // Automatic real polling loop ONLY while active Veo jobs exist in PostgreSQL
  useEffect(() => {
    const activeJobs = jobs.filter((j) => ACTIVE_STATUSES.has(j.generation_status));
    if (activeJobs.length === 0 || !selectedProjectId) return;

    const timer = window.setInterval(async () => {
      await Promise.all(activeJobs.map((j) => pollVideoJob(j.id).catch(() => null)));
      refreshProjectData(selectedProjectId).catch(() => null);
    }, 5000);

    return () => window.clearInterval(timer);
  }, [jobs, selectedProjectId, refreshProjectData]);

  const handleGenerate = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedProjectId) return;
    setError(null);
    setSubmitting(true);

    try {
      await generateVideoClip({
        project_id: selectedProjectId,
        prompt,
        model_id: modelId,
        duration_seconds: durationSeconds,
        negative_prompt: negativePrompt.trim() || undefined,
      });
      setPrompt('');
      await refreshProjectData(selectedProjectId);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : 'Failed to submit video generation job.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleRetry = async (jobId: string) => {
    setError(null);
    try {
      await retryVideoJob(jobId);
      if (selectedProjectId) await refreshProjectData(selectedProjectId);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Retry request failed.');
    }
  };

  const handleCancel = async (jobId: string) => {
    setError(null);
    try {
      await cancelVideoJob(jobId);
      if (selectedProjectId) await refreshProjectData(selectedProjectId);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Cancel request failed.');
    }
  };

  const handleManualPoll = async (jobId: string) => {
    setError(null);
    try {
      await pollVideoJob(jobId);
      if (selectedProjectId) await refreshProjectData(selectedProjectId);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Polling job failed.');
    }
  };

  return (
    <AppShell>
      <div className="space-y-8">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#e7c868]">
            Vertex AI Veo Asynchronous Pipeline
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#f5f2eb] mt-1">
            Video Generation Studio
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Dispatch asynchronous Veo clip jobs through Cloud Tasks, poll Vertex AI operations, and preview private Cloud Storage clips via signed URLs.
          </p>
        </div>

        {settings && !settings.readiness.veo_ready && (
          <div className="rounded-xl bg-amber-950/35 border border-amber-500/35 p-4 flex items-start gap-3">
            <AlertTriangle className="h-5 w-5 text-amber-300 shrink-0 mt-0.5" />
            <div className="text-xs text-amber-100/90 space-y-1">
              <p className="font-semibold text-amber-200">
                Cloud Video Infrastructure Pending Configuration
              </p>
              <p>
                Live Veo clip execution requires upgrading your Google Cloud project and configuring{' '}
                <code className="font-mono-code">GCS_MEDIA_BUCKET</code> and{' '}
                <code className="font-mono-code">CLOUD_RUN_WORKER_URL</code>. Check{' '}
                <Link to="/ops/settings" className="underline text-[#e7c868]">
                  API Settings
                </Link>{' '}
                for live readiness flags.
              </p>
            </div>
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="rounded-xl bg-rose-950/45 border border-rose-500/40 p-4 text-xs text-rose-200"
          >
            {error}
          </div>
        )}

        {loading ? (
          <div className="surface-panel rounded-xl p-8 text-center text-sm text-slate-400">
            Loading Video Studio...
          </div>
        ) : projects.length === 0 ? (
          <div className="surface-panel-gold rounded-xl p-8 text-center space-y-3">
            <p className="text-sm text-slate-300">
              Create a mythology project on the Dashboard before submitting video clip jobs.
            </p>
            <Link
              to="/dashboard"
              className="gold-action-btn inline-flex items-center px-4 py-2 rounded-lg text-xs"
            >
              Go to Main Dashboard
            </Link>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
            {/* Job Submission Form */}
            <form
              onSubmit={handleGenerate}
              className="lg:col-span-2 surface-panel-gold rounded-2xl p-6 space-y-4 h-fit"
            >
              <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                Submit Scene Clip Job
              </h2>

              <div>
                <label htmlFor="veo-project" className="block text-xs font-medium text-slate-300 mb-1.5">
                  Target Project
                </label>
                <select
                  id="veo-project"
                  value={selectedProjectId}
                  onChange={(e) => setSelectedProjectId(e.target.value)}
                  className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-sm text-[#f5f2eb] focus:outline-none focus:border-[#d4af37]/60"
                >
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.title}
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="veo-model" className="block text-xs font-medium text-slate-300 mb-1.5">
                    Veo Model
                  </label>
                  <select
                    id="veo-model"
                    value={modelId}
                    onChange={(e) => setModelId(e.target.value)}
                    className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-2.5 py-2 text-xs font-mono-code text-[#f5f2eb] focus:outline-none focus:border-[#d4af37]/60"
                  >
                    {(settings?.supported_veo_models ?? ['veo-3.1-fast-generate-001']).map((m) => (
                      <option key={m} value={m}>
                        {m}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="veo-duration" className="block text-xs font-medium text-slate-300 mb-1.5">
                    Clip Duration
                  </label>
                  <select
                    id="veo-duration"
                    value={durationSeconds}
                    onChange={(e) => setDurationSeconds(Number(e.target.value))}
                    className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-sm text-[#f5f2eb] focus:outline-none focus:border-[#d4af37]/60"
                  >
                    <option value={4}>4 seconds</option>
                    <option value={6}>6 seconds</option>
                    <option value={8}>8 seconds</option>
                  </select>
                </div>
              </div>

              <div>
                <label htmlFor="veo-prompt" className="block text-xs font-medium text-slate-300 mb-1.5">
                  Cinematic Visual Prompt
                </label>
                <textarea
                  id="veo-prompt"
                  required
                  minLength={10}
                  rows={4}
                  value={prompt}
                  onChange={(e) => setPrompt(e.target.value)}
                  placeholder="Describe camera movement, lighting, temple/forest setting, and respectful classical character iconography..."
                  className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3.5 py-2.5 text-sm text-[#f5f2eb] placeholder-slate-500 focus:outline-none focus:border-[#d4af37]/60"
                />
              </div>

              <div>
                <label htmlFor="veo-neg-prompt" className="block text-xs font-medium text-slate-300 mb-1.5">
                  Negative Prompt (Optional)
                </label>
                <input
                  id="veo-neg-prompt"
                  type="text"
                  value={negativePrompt}
                  onChange={(e) => setNegativePrompt(e.target.value)}
                  placeholder="modern clothing, text overlay, watermark, distorted hands"
                  className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3.5 py-2 text-xs text-[#f5f2eb] placeholder-slate-500 focus:outline-none focus:border-[#d4af37]/60"
                />
              </div>

              <div className="pt-2 flex items-center justify-between text-[11px] text-slate-400">
                <span>
                  Est. clip cost: ${settings?.veo_cost_estimate_per_clip_usd.toFixed(2) ?? '0.75'}
                </span>
                <span>Idempotent · Max 3 retries</span>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="gold-action-btn w-full py-2.5 rounded-lg text-sm inline-flex items-center justify-center gap-2 cursor-pointer"
              >
                {submitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Dispatching Job...
                  </>
                ) : (
                  <>
                    <Play className="h-4 w-4" />
                    Dispatch Veo Job
                  </>
                )}
              </button>
            </form>

            {/* Job Queue & Media Library */}
            <div className="lg:col-span-3 space-y-6">
              <section className="surface-panel rounded-2xl p-6 space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                    Async Generation Jobs
                  </h2>
                  <button
                    type="button"
                    onClick={() => selectedProjectId && refreshProjectData(selectedProjectId)}
                    className="inline-flex items-center gap-1.5 text-xs text-[#e7c868] hover:underline cursor-pointer"
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    Sync
                  </button>
                </div>

                {jobs.length === 0 ? (
                  <p className="text-xs text-slate-400 py-6 text-center">
                    No video jobs recorded for this project yet.
                  </p>
                ) : (
                  <div className="space-y-3">
                    {jobs.map((job) => (
                      <div
                        key={job.id}
                        className="rounded-xl bg-[#070b15] border border-slate-800/90 p-4 space-y-3"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span
                            className={`text-[11px] font-mono-code uppercase px-2.5 py-0.5 rounded-full border ${
                              STATUS_BADGE[job.generation_status]
                            }`}
                          >
                            {job.generation_status}
                          </span>
                          <span className="text-[11px] font-mono-code text-slate-400">
                            {job.model_id} · Attempt {job.attempt_count}/{job.max_attempts}
                          </span>
                        </div>

                        <p className="text-xs text-slate-200 leading-relaxed">{job.prompt}</p>

                        {job.veo_operation_id && (
                          <p className="text-[11px] font-mono-code text-slate-400 truncate">
                            Op: {job.veo_operation_id}
                          </p>
                        )}

                        {job.error_message && (
                          <p className="text-xs text-rose-300 bg-rose-950/35 border border-rose-500/30 rounded px-2.5 py-1.5">
                            {job.error_message}
                          </p>
                        )}

                        {job.signed_video_url && (
                          <video
                            controls
                            className="w-full rounded-lg border border-slate-800 max-h-64 bg-black"
                            src={resolveMediaUrl(job.signed_video_url)}
                          />
                        )}

                        <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-800/70 text-[11px] text-slate-400">
                          <span className="font-mono-code">
                            Est: ${Number(job.generation_cost_estimate).toFixed(2)}
                          </span>
                          <div className="flex items-center gap-2">
                            {ACTIVE_STATUSES.has(job.generation_status) && (
                              <>
                                <button
                                  type="button"
                                  onClick={() => handleManualPoll(job.id)}
                                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-700 text-slate-200 hover:bg-slate-800 cursor-pointer"
                                >
                                  <RefreshCw className="h-3 w-3" />
                                  Poll
                                </button>
                                <button
                                  type="button"
                                  onClick={() => handleCancel(job.id)}
                                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-rose-500/35 text-rose-300 hover:bg-rose-950/40 cursor-pointer"
                                >
                                  <XCircle className="h-3 w-3" />
                                  Cancel
                                </button>
                              </>
                            )}
                            {(job.generation_status === 'failed' ||
                              job.generation_status === 'cancelled') &&
                              job.attempt_count < job.max_attempts && (
                                <button
                                  type="button"
                                  onClick={() => handleRetry(job.id)}
                                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-[#d4af37]/40 text-[#e7c868] hover:bg-[#d4af37]/10 cursor-pointer"
                                >
                                  <RotateCcw className="h-3 w-3" />
                                  Retry
                                </button>
                              )}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              <section className="surface-panel rounded-2xl p-6 space-y-3">
                <div className="flex items-center gap-2">
                  <Film className="h-4 w-4 text-[#e7c868]" />
                  <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                    Cloud Storage Media Assets
                  </h2>
                </div>
                {mediaItems.length === 0 ? (
                  <p className="text-xs text-slate-400">
                    Completed Veo clips and reference assets will appear here with short-lived signed URLs.
                  </p>
                ) : (
                  <div className="space-y-2.5">
                    {mediaItems.map((item) => (
                      <div
                        key={item.id}
                        className="rounded-lg bg-[#070b15] border border-slate-800 p-3 flex items-center justify-between gap-3"
                      >
                        <div className="min-w-0">
                          <p className="text-xs font-medium text-slate-200">{item.title}</p>
                          <p className="text-[11px] font-mono-code text-slate-400 truncate">
                            {item.gcs_uri}
                          </p>
                        </div>
                        {item.signed_url ? (
                          <a
                            href={resolveMediaUrl(item.signed_url)}
                            target="_blank"
                            rel="noreferrer"
                            className="text-xs text-[#e7c868] hover:underline shrink-0"
                          >
                            Signed URL
                          </a>
                        ) : (
                          <span className="text-[11px] text-amber-300 shrink-0">Private GCS</span>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
