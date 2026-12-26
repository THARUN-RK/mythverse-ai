import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Loader2, Mic, Volume2 } from 'lucide-react';
import { ApiError, resolveMediaUrl } from '../api/client';
import { fetchProjectNarrations, generateVoiceNarration } from '../api/phase4';
import { fetchProjects } from '../api/projects';
import { AppShell } from '../components/layout/AppShell';
import {
  LANGUAGE_LABELS,
  type NarrationItem,
  type Project,
  type SupportedLanguage,
} from '../types';

const VOICE_PRESETS = ['Kore', 'Charon', 'Aoede', 'Fenrir', 'Puck', 'Fola'];

export function VoiceStudioPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState('');
  const [narrations, setNarrations] = useState<NarrationItem[]>([]);
  const [language, setLanguage] = useState<SupportedLanguage>('en');
  const [voiceName, setVoiceName] = useState('Kore');
  const [styleHint, setStyleHint] = useState('Dignified, warm, cinematic documentary narrator');
  const [customText, setCustomText] = useState('');
  const [loading, setLoading] = useState(true);
  const [synthesizing, setSynthesizing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const reloadNarrations = useCallback(async (projectId: string) => {
    if (!projectId) return;
    const res = await fetchProjectNarrations(projectId);
    setNarrations(res.narrations);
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
    fetchProjectNarrations(selectedProjectId)
      .then((res) => {
        if (active) setNarrations(res.narrations);
      })
      .catch(() => null);
    return () => {
      active = false;
    };
  }, [selectedProjectId]);

  const handleSynthesize = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedProjectId) return;
    setError(null);
    setNotice(null);
    setSynthesizing(true);
    try {
      const created = await generateVoiceNarration({
        project_id: selectedProjectId,
        language,
        voice_name: voiceName,
        style_hint: styleHint,
        custom_text: customText.trim() || undefined,
      });
      setCustomText('');
      setNotice(`Synthesized ${created.language.toUpperCase()} narration (${created.duration_seconds ?? 0}s).`);
      await reloadNarrations(selectedProjectId);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Voice synthesis failed.');
    } finally {
      setSynthesizing(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-8">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#e7c868]">
              Multilingual Neural Narration
            </p>
            <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#f5f2eb] mt-1">
              Voice Studio
            </h1>
            <p className="text-sm text-slate-400 mt-1">
              Generate expressive English, Hindi, and Kannada voiceovers archived directly to private Cloud Storage.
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
            Loading Voice Studio...
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
            <form onSubmit={handleSynthesize} className="lg:col-span-2 surface-panel-gold rounded-2xl p-6 space-y-4 h-fit">
              <div className="flex items-center gap-2 text-[#e7c868]">
                <Mic className="h-4 w-4" />
                <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                  Synthesize Narration
                </h2>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-slate-300 mb-1">Language</label>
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
                  <label className="block text-xs text-slate-300 mb-1">Voice Persona</label>
                  <select
                    value={voiceName}
                    onChange={(e) => setVoiceName(e.target.value)}
                    className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                  >
                    {VOICE_PRESETS.map((v) => (
                      <option key={v} value={v}>
                        {v}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs text-slate-300 mb-1">Delivery & Tone Instruction</label>
                <input
                  type="text"
                  required
                  value={styleHint}
                  onChange={(e) => setStyleHint(e.target.value)}
                  className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                />
              </div>

              <div>
                <label className="block text-xs text-slate-300 mb-1">
                  Custom Narration Text (Optional — defaults to localized screenplay)
                </label>
                <textarea
                  rows={4}
                  value={customText}
                  onChange={(e) => setCustomText(e.target.value)}
                  placeholder="Leave blank to narrate the project's script/scenes automatically..."
                  className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                />
              </div>

              <button
                type="submit"
                disabled={synthesizing || !selectedProjectId}
                className="gold-action-btn w-full py-2.5 rounded-lg text-xs inline-flex items-center justify-center gap-2 cursor-pointer"
              >
                {synthesizing ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    Synthesizing Audio...
                  </>
                ) : (
                  <>
                    <Volume2 className="h-3.5 w-3.5" />
                    Generate Voice Narration
                  </>
                )}
              </button>
            </form>

            <section className="lg:col-span-3 surface-panel rounded-2xl p-6 space-y-4">
              <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                Recorded Narration Tracks ({narrations.length})
              </h2>
              {narrations.length === 0 ? (
                <p className="text-xs text-slate-400 py-8 text-center">
                  No voice narration tracks generated for this project yet.
                </p>
              ) : (
                <div className="space-y-3">
                  {narrations.map((item) => (
                    <div key={item.id} className="rounded-xl bg-[#070b15] border border-slate-800 p-4 space-y-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <span className="font-mono-code uppercase text-[#e7c868]">
                          {item.language} · Voice: {item.voice_name}
                        </span>
                        <span className="font-mono-code text-slate-400">
                          {item.duration_seconds ? `${item.duration_seconds}s` : item.status}
                        </span>
                      </div>
                      <p className="text-xs text-slate-300 line-clamp-3">{item.script_text}</p>
                      {item.signed_audio_url ? (
                        <audio controls className="w-full h-9" src={resolveMediaUrl(item.signed_audio_url)} />
                      ) : (
                        item.gcs_uri && (
                          <p className="text-[11px] font-mono-code text-slate-500 truncate">
                            {item.gcs_uri}
                          </p>
                        )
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
