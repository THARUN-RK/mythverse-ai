import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { CheckCircle2, Film, Loader2, Scissors } from 'lucide-react';
import { ApiError, resolveMediaUrl } from '../api/client';
import { fetchProjectRenders, renderProjectVideo } from '../api/phase4';
import { fetchProjects } from '../api/projects';
import { AppShell } from '../components/layout/AppShell';
import {
  LANGUAGE_LABELS,
  type GeneratedVideoItem,
  type Project,
  type SupportedLanguage,
} from '../types';

export function VideoEditorPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState('');
  const [ffmpegAvailable, setFfmpegAvailable] = useState(false);
  const [videos, setVideos] = useState<GeneratedVideoItem[]>([]);
  const [language, setLanguage] = useState<SupportedLanguage>('en');
  const [includeSubtitles, setIncludeSubtitles] = useState(true);
  const [bgmVolume, setBgmVolume] = useState(0.18);
  const [loading, setLoading] = useState(true);
  const [rendering, setRendering] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const reloadRenders = useCallback(async (projectId: string) => {
    if (!projectId) return;
    const res = await fetchProjectRenders(projectId);
    setFfmpegAvailable(res.ffmpeg_available);
    setVideos(res.videos);
  }, []);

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
    fetchProjectRenders(selectedProjectId)
      .then((res) => {
        if (!active) return;
        setFfmpegAvailable(res.ffmpeg_available);
        setVideos(res.videos);
      })
      .catch(() => null);
    return () => {
      active = false;
    };
  }, [selectedProjectId]);

  const handleRender = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedProjectId) return;
    setError(null);
    setNotice(null);
    setRendering(true);
    try {
      const rendered = await renderProjectVideo(selectedProjectId, {
        language,
        include_subtitles: includeSubtitles,
        bgm_volume: bgmVolume,
      });
      setNotice(
        `FFmpeg assembled ${rendered.resolution ?? ''} (${rendered.duration_seconds ?? 0}s) in ${rendered.language.toUpperCase()}.`
      );
      await reloadRenders(selectedProjectId);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Video assembly failed.');
    } finally {
      setRendering(false);
    }
  };

  const sceneClips = videos.filter((v) => v.video_type === 'scene_clip');
  const finalRenders = videos.filter((v) => v.video_type === 'final_render');

  return (
    <AppShell>
      <div className="space-y-8">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#e7c868]">
              FFmpeg Composition & Mastering
            </p>
            <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#f5f2eb] mt-1">
              Video Editor
            </h1>
            <p className="text-sm text-slate-400 mt-1">
              Combine Veo scene clips, multilingual narration, background music, and burned SRT subtitles into YouTube-ready renders.
            </p>
          </div>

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
        </div>

        {error && (
          <div role="alert" className="rounded-xl bg-rose-950/45 border border-rose-500/40 p-4 text-xs text-rose-200">
            {error}
          </div>
        )}
        {notice && (
          <div className="rounded-xl bg-emerald-950/40 border border-emerald-500/35 p-4 text-xs text-emerald-200">
            {notice}
          </div>
        )}

        {loading ? (
          <div className="surface-panel rounded-xl p-8 text-center text-sm text-slate-400">
            Loading Video Editor...
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
            <form onSubmit={handleRender} className="lg:col-span-2 surface-panel-gold rounded-2xl p-6 space-y-4 h-fit">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-[#e7c868]">
                  <Scissors className="h-4 w-4" />
                  <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                    FFmpeg Render Job
                  </h2>
                </div>
                <span
                  className={`text-[11px] font-mono-code inline-flex items-center gap-1 ${
                    ffmpegAvailable ? 'text-emerald-300' : 'text-rose-300'
                  }`}
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  {ffmpegAvailable ? 'FFmpeg Ready' : 'FFmpeg Missing'}
                </span>
              </div>

              <div className="rounded-lg bg-[#070b15] border border-slate-800 p-3 text-xs text-slate-300 flex justify-between">
                <span>Available Veo Scene Clips</span>
                <strong className="font-mono-code text-[#e7c868]">{sceneClips.length}</strong>
              </div>

              <div>
                <label className="block text-xs text-slate-300 mb-1">Render Language Track</label>
                <select
                  value={language}
                  onChange={(e) => setLanguage(e.target.value as SupportedLanguage)}
                  className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                >
                  <option value="en">{LANGUAGE_LABELS.en}</option>
                  <option value="hi">{LANGUAGE_LABELS.hi}</option>
                  <option value="kn">{LANGUAGE_LABELS.kn}</option>
                </select>
              </div>

              <div>
                <label className="block text-xs text-slate-300 mb-1">
                  Background Music Mix ({Math.round(bgmVolume * 100)}%)
                </label>
                <input
                  type="range"
                  min={0}
                  max={0.5}
                  step={0.02}
                  value={bgmVolume}
                  onChange={(e) => setBgmVolume(Number(e.target.value))}
                  className="w-full accent-[#d4af37]"
                />
              </div>

              <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                <input
                  type="checkbox"
                  checked={includeSubtitles}
                  onChange={(e) => setIncludeSubtitles(e.target.checked)}
                  className="accent-[#d4af37]"
                />
                Burn localized SRT subtitles into video
              </label>

              <button
                type="submit"
                disabled={rendering || !selectedProjectId || !ffmpegAvailable}
                className="gold-action-btn w-full py-2.5 rounded-lg text-xs inline-flex items-center justify-center gap-2 cursor-pointer"
              >
                {rendering ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    Assembling via FFmpeg...
                  </>
                ) : (
                  <>
                    <Film className="h-3.5 w-3.5" />
                    Assemble Final Video
                  </>
                )}
              </button>
            </form>

            <section className="lg:col-span-3 surface-panel rounded-2xl p-6 space-y-4">
              <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                Final Rendered Videos ({finalRenders.length})
              </h2>
              {finalRenders.length === 0 ? (
                <p className="text-xs text-slate-400 py-8 text-center">
                  No assembled final videos yet. Generate scene clips in Video Studio, then assemble here.
                </p>
              ) : (
                <div className="space-y-4">
                  {finalRenders.map((vid) => (
                    <div key={vid.id} className="rounded-xl bg-[#070b15] border border-slate-800 p-4 space-y-3">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <span className="font-mono-code uppercase text-[#e7c868]">
                          {vid.language} · {vid.aspect_ratio} · {vid.resolution ?? 'pending'}
                        </span>
                        <span className="font-mono-code text-slate-400">
                          {vid.duration_seconds ? `${vid.duration_seconds}s` : '—'} · QA: {vid.qa_status}
                        </span>
                      </div>
                      {vid.signed_video_url ? (
                        <video controls className="w-full rounded-lg border border-slate-800 max-h-72 bg-black" src={resolveMediaUrl(vid.signed_video_url)} />
                      ) : (
                        <p className="text-[11px] font-mono-code text-slate-400 truncate">
                          {vid.gcs_uri}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
        )}
      </div>
    </AppShell>
  );
}
