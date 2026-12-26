import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  BarChart3,
  CheckCircle2,
  Coins,
  ExternalLink,
  Globe2,
  Loader2,
  RefreshCw,
} from 'lucide-react';
import { ApiError } from '../api/client';
import { fetchProjectAnalytics } from '../api/phase5';
import { fetchProjects } from '../api/projects';
import { AppShell } from '../components/layout/AppShell';
import {
  LANGUAGE_LABELS,
  SOURCE_CLASSIFICATION_LABELS,
  type Project,
  type ProjectAnalyticsResponse,
  type SupportedLanguage,
} from '../types';

const LANGS: SupportedLanguage[] = ['en', 'hi', 'kn'];

export function AnalyticsPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState('');
  const [analytics, setAnalytics] = useState<ProjectAnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSyncYouTube = useCallback(async () => {
    if (!selectedProjectId) return;
    setError(null);
    setSyncing(true);
    try {
      const data = await fetchProjectAnalytics(selectedProjectId, true);
      setAnalytics(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Unable to sync YouTube stats.');
    } finally {
      setSyncing(false);
    }
  }, [selectedProjectId]);

  useEffect(() => {
    let active = true;
    fetchProjects()
      .then((res) => {
        if (!active) return;
        setProjects(res.projects);
        if (res.projects.length > 0) setSelectedProjectId(res.projects[0].id);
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
    fetchProjectAnalytics(selectedProjectId, false)
      .then((data) => {
        if (active) {
          setAnalytics(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof ApiError ? err.detail : 'Unable to load analytics.');
        }
      });
    return () => {
      active = false;
    };
  }, [selectedProjectId]);

  return (
    <AppShell>
      <div className="space-y-8">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#e7c868]">
              Production & YouTube Telemetry
            </p>
            <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#f5f2eb] mt-1">
              Project Analytics
            </h1>
            <p className="text-sm text-slate-400 mt-1">
              Live database telemetry covering pipeline progression, source accuracy breakdown, Veo job reliability, cost usage, and YouTube views.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {projects.length > 0 && (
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
            )}
            <button
              type="button"
              disabled={syncing || !selectedProjectId}
              onClick={handleSyncYouTube}
              className="rounded-lg border border-[#d4af37]/40 bg-[#d4af37]/10 px-3.5 py-2 text-xs text-[#f3df96] hover:bg-[#d4af37]/20 inline-flex items-center gap-1.5 cursor-pointer"
            >
              {syncing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
              Sync YouTube Stats
            </button>
          </div>
        </div>

        {error && (
          <div role="alert" className="rounded-xl bg-rose-950/45 border border-rose-500/40 p-4 text-xs text-rose-200">
            {error}
          </div>
        )}

        {loading || !analytics ? (
          <div className="surface-panel rounded-xl p-8 text-center text-sm text-slate-400">
            {projects.length === 0 ? 'Create a project to view telemetry.' : 'Loading analytics...'}
          </div>
        ) : (
          <div className="space-y-6">
            {/* KPI Row */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="surface-panel-gold rounded-xl p-5 space-y-2">
                <div className="flex items-center justify-between text-xs text-slate-400">
                  <span>Pipeline Completion</span>
                  <Activity className="h-4 w-4 text-[#e7c868]" />
                </div>
                <div className="text-2xl font-display font-bold text-[#f5f2eb]">
                  {analytics.pipeline.completion_percentage}%
                </div>
                <div className="w-full h-1.5 rounded-full bg-slate-800 overflow-hidden">
                  <div
                    className="h-full bg-[#d4af37]"
                    style={{ width: `${analytics.pipeline.completion_percentage}%` }}
                  />
                </div>
                <div className="text-[11px] font-mono-code text-slate-400">
                  Step {analytics.pipeline.current_step}/{analytics.pipeline.total_steps} · {analytics.pipeline.project_status}
                </div>
              </div>

              <div className="surface-panel rounded-xl p-5 space-y-2">
                <div className="flex items-center justify-between text-xs text-slate-400">
                  <span>Veo Job Success Rate</span>
                  <BarChart3 className="h-4 w-4 text-emerald-400" />
                </div>
                <div className="text-2xl font-display font-bold text-[#f5f2eb]">
                  {analytics.video_jobs.success_rate_percentage}%
                </div>
                <div className="text-[11px] font-mono-code text-slate-400">
                  {analytics.video_jobs.succeeded_jobs}/{analytics.video_jobs.total_jobs} jobs · {analytics.video_jobs.total_retries} retries
                </div>
              </div>

              <div className="surface-panel rounded-xl p-5 space-y-2">
                <div className="flex items-center justify-between text-xs text-slate-400">
                  <span>QA & Approved Videos</span>
                  <CheckCircle2 className="h-4 w-4 text-[#e7c868]" />
                </div>
                <div className="text-2xl font-display font-bold text-[#f5f2eb]">
                  {analytics.user_approved_videos}
                </div>
                <div className="text-[11px] font-mono-code text-slate-400">
                  QA Passed: {analytics.qa_passed_videos} · Flagged: {analytics.qa_flagged_videos}
                </div>
              </div>

              <div className="surface-panel rounded-xl p-5 space-y-2">
                <div className="flex items-center justify-between text-xs text-slate-400">
                  <span>Estimated Project Cost</span>
                  <Coins className="h-4 w-4 text-[#e7c868]" />
                </div>
                <div className="text-2xl font-display font-bold text-[#f5f2eb]">
                  ${Number(analytics.estimated_cost_usd).toFixed(4)}
                </div>
                <div className="text-[11px] font-mono-code text-slate-400">
                  Budget Limit: ${Number(analytics.cost_limit_usd).toFixed(2)}
                </div>
              </div>
            </div>

            {/* Source Tier Breakdown + Multilingual Coverage */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <section className="surface-panel rounded-2xl p-6 space-y-4">
                <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                  Mythology Accuracy Source Tiers ({analytics.pipeline.sources_count})
                </h2>
                {analytics.source_breakdown.length === 0 ? (
                  <p className="text-xs text-slate-400">No citations recorded yet. Run Research Studio first.</p>
                ) : (
                  <div className="space-y-2.5">
                    {analytics.source_breakdown.map((row) => (
                      <div
                        key={row.classification}
                        className="flex items-center justify-between rounded-lg bg-[#070b15] border border-slate-800 px-3.5 py-2.5 text-xs"
                      >
                        <span className="text-slate-200">
                          {SOURCE_CLASSIFICATION_LABELS[row.classification] ?? row.classification}
                        </span>
                        <span className="font-mono-code text-[#e7c868]">{row.count}</span>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              <section className="surface-panel rounded-2xl p-6 space-y-4">
                <div className="flex items-center gap-2">
                  <Globe2 className="h-4 w-4 text-[#e7c868]" />
                  <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                    Multilingual Coverage Matrix
                  </h2>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs text-left">
                    <thead>
                      <tr className="border-b border-slate-800 text-slate-400">
                        <th className="py-2">Language</th>
                        <th className="py-2">Script</th>
                        <th className="py-2">Subtitles</th>
                        <th className="py-2">Voice</th>
                        <th className="py-2">Render</th>
                      </tr>
                    </thead>
                    <tbody>
                      {LANGS.map((lang) => (
                        <tr key={lang} className="border-b border-slate-800/50">
                          <td className="py-2.5 text-[#f5f2eb]">{LANGUAGE_LABELS[lang]}</td>
                          {[
                            analytics.multilingual.story_languages.includes(lang),
                            analytics.multilingual.subtitle_languages.includes(lang),
                            analytics.multilingual.narration_languages.includes(lang),
                            analytics.multilingual.render_languages.includes(lang),
                          ].map((ok, i) => (
                            <td key={`${lang}-${i}`} className="py-2.5 font-mono-code">
                              {ok ? (
                                <span className="text-emerald-400">Ready</span>
                              ) : (
                                <span className="text-slate-500">—</span>
                              )}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </div>

            {/* Cost By Service + YouTube Metrics */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <section className="surface-panel rounded-2xl p-6 space-y-4">
                <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                  Usage Cost By Service
                </h2>
                {analytics.cost_by_service.length === 0 ? (
                  <p className="text-xs text-slate-400">No billable operations recorded yet.</p>
                ) : (
                  <div className="space-y-2">
                    {analytics.cost_by_service.map((svc) => (
                      <div
                        key={svc.service_name}
                        className="flex items-center justify-between rounded-lg bg-[#070b15] border border-slate-800 px-3.5 py-2.5 text-xs"
                      >
                        <div>
                          <span className="font-mono-code text-slate-200">{svc.service_name}</span>
                          <span className="text-slate-400 ml-2">({svc.operation_count} ops)</span>
                        </div>
                        <span className="font-mono-code text-[#e7c868]">
                          ${Number(svc.total_cost_usd).toFixed(4)}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              <section className="surface-panel rounded-2xl p-6 space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                    YouTube Distribution ({analytics.youtube.published_videos_count})
                  </h2>
                  <span className="text-[11px] font-mono-code text-slate-400">
                    Sync: {analytics.youtube.live_sync_status}
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-3 text-center">
                  <div className="rounded-lg bg-[#070b15] border border-slate-800 p-3">
                    <div className="text-lg font-display font-bold text-[#e7c868]">
                      {analytics.youtube.total_views}
                    </div>
                    <div className="text-[11px] text-slate-400">Views</div>
                  </div>
                  <div className="rounded-lg bg-[#070b15] border border-slate-800 p-3">
                    <div className="text-lg font-display font-bold text-[#f5f2eb]">
                      {analytics.youtube.total_likes}
                    </div>
                    <div className="text-[11px] text-slate-400">Likes</div>
                  </div>
                  <div className="rounded-lg bg-[#070b15] border border-slate-800 p-3">
                    <div className="text-lg font-display font-bold text-[#f5f2eb]">
                      {analytics.youtube.total_comments}
                    </div>
                    <div className="text-[11px] text-slate-400">Comments</div>
                  </div>
                </div>
                {analytics.youtube.videos.map((v) => (
                  <div
                    key={v.id}
                    className="flex items-center justify-between rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs"
                  >
                    <span className="truncate text-slate-200">{v.title}</span>
                    {v.external_url && (
                      <a
                        href={v.external_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-[#e7c868] hover:underline shrink-0 ml-2"
                      >
                        YouTube <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                ))}
              </section>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
