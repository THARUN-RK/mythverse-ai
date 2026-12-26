import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Globe2, Languages, Loader2, Save } from 'lucide-react';
import { ApiError } from '../api/client';
import {
  fetchProjectTranslations,
  generateTranslations,
  saveManualSubtitle,
} from '../api/phase4';
import { fetchProjects } from '../api/projects';
import { AppShell } from '../components/layout/AppShell';
import {
  LANGUAGE_LABELS,
  type Project,
  type Story,
  type SubtitleItem,
  type SupportedLanguage,
} from '../types';

const ALL_LANGS: SupportedLanguage[] = ['en', 'hi', 'kn'];

export function LanguageManagerPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState('');
  const [stories, setStories] = useState<Story[]>([]);
  const [subtitles, setSubtitles] = useState<SubtitleItem[]>([]);
  const [targetLangs, setTargetLangs] = useState<SupportedLanguage[]>(['en', 'hi', 'kn']);
  const [loading, setLoading] = useState(true);
  const [translating, setTranslating] = useState(false);

  const [srtLang, setSrtLang] = useState<SupportedLanguage>('en');
  const [srtContent, setSrtContent] = useState('');
  const [savingSrt, setSavingSrt] = useState(false);

  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const reloadTranslations = useCallback(async (projectId: string) => {
    if (!projectId) return;
    const res = await fetchProjectTranslations(projectId);
    setStories(res.stories);
    setSubtitles(res.subtitles);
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
    fetchProjectTranslations(selectedProjectId)
      .then((res) => {
        if (!active) return;
        setStories(res.stories);
        setSubtitles(res.subtitles);
      })
      .catch(() => null);
    return () => {
      active = false;
    };
  }, [selectedProjectId]);

  const toggleLang = (lang: SupportedLanguage) => {
    setTargetLangs((prev) =>
      prev.includes(lang)
        ? prev.length === 1
          ? prev
          : prev.filter((item) => item !== lang)
        : [...prev, lang]
    );
  };

  const handleTranslate = async () => {
    if (!selectedProjectId) return;
    setError(null);
    setNotice(null);
    setTranslating(true);
    try {
      const res = await generateTranslations({
        project_id: selectedProjectId,
        target_languages: targetLangs,
      });
      setNotice(
        `Localized ${res.translated_stories.length} scripts and generated ${res.subtitles.length} SRT subtitle tracks.`
      );
      await reloadTranslations(selectedProjectId);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Translation failed.');
    } finally {
      setTranslating(false);
    }
  };

  const handleSaveManualSrt = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedProjectId) return;
    setError(null);
    setSavingSrt(true);
    try {
      await saveManualSubtitle({
        project_id: selectedProjectId,
        language: srtLang,
        format: 'srt',
        content: srtContent,
      });
      setSrtContent('');
      setNotice(`Saved ${LANGUAGE_LABELS[srtLang]} SRT subtitle track.`);
      await reloadTranslations(selectedProjectId);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Failed to save subtitle track.');
    } finally {
      setSavingSrt(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-8">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#e7c868]">
              Multilingual Script & Subtitle Engine
            </p>
            <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#f5f2eb] mt-1">
              Language Manager
            </h1>
            <p className="text-sm text-slate-400 mt-1">
              Localize mythology scripts and timed SRT subtitles across English, Hindi, and Kannada while preserving authentic epic terms.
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
            Loading Language Manager...
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
            <div className="lg:col-span-2 space-y-6">
              <div className="surface-panel-gold rounded-2xl p-6 space-y-4">
                <div className="flex items-center gap-2 text-[#e7c868]">
                  <Languages className="h-4 w-4" />
                  <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                    Translation Agent
                  </h2>
                </div>

                <div className="space-y-2">
                  <span className="text-xs text-slate-300 block">Target Languages</span>
                  <div className="flex flex-wrap gap-2">
                    {ALL_LANGS.map((lang) => {
                      const active = targetLangs.includes(lang);
                      return (
                        <button
                          key={lang}
                          type="button"
                          onClick={() => toggleLang(lang)}
                          className={`px-3 py-2 rounded-lg text-xs border cursor-pointer ${
                            active
                              ? 'bg-[#d4af37]/18 border-[#d4af37]/50 text-[#e7c868]'
                              : 'bg-[#070b15] border-slate-800 text-slate-400'
                          }`}
                        >
                          {LANGUAGE_LABELS[lang]}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <button
                  type="button"
                  disabled={translating || !selectedProjectId}
                  onClick={handleTranslate}
                  className="gold-action-btn w-full py-2.5 rounded-lg text-xs inline-flex items-center justify-center gap-2 cursor-pointer"
                >
                  {translating ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      Translating & Building Subtitles...
                    </>
                  ) : (
                    <>
                      <Globe2 className="h-3.5 w-3.5" />
                      Translate Screenplay & Build SRT
                    </>
                  )}
                </button>
              </div>

              <form onSubmit={handleSaveManualSrt} className="surface-panel rounded-2xl p-6 space-y-3">
                <h3 className="font-display text-sm font-semibold text-[#f5f2eb]">
                  Save Custom SRT Subtitle Track
                </h3>
                <select
                  value={srtLang}
                  onChange={(e) => setSrtLang(e.target.value as SupportedLanguage)}
                  className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                >
                  {ALL_LANGS.map((l) => (
                    <option key={l} value={l}>
                      {LANGUAGE_LABELS[l]}
                    </option>
                  ))}
                </select>
                <textarea
                  required
                  rows={5}
                  value={srtContent}
                  onChange={(e) => setSrtContent(e.target.value)}
                  placeholder={'1\n00:00:00,000 --> 00:00:04,000\nAt dawn on Kurukshetra...'}
                  className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs font-mono-code text-[#f5f2eb]"
                />
                <button
                  type="submit"
                  disabled={savingSrt || !selectedProjectId}
                  className="w-full py-2 rounded-lg text-xs font-medium border border-[#d4af37]/40 text-[#e7c868] hover:bg-[#d4af37]/10 inline-flex items-center justify-center gap-1.5 cursor-pointer"
                >
                  <Save className="h-3.5 w-3.5" />
                  {savingSrt ? 'Saving...' : 'Save SRT Track'}
                </button>
              </form>
            </div>

            <div className="lg:col-span-3 space-y-6">
              <section className="surface-panel rounded-2xl p-6 space-y-3">
                <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                  Localized Scripts ({stories.length})
                </h2>
                {stories.length === 0 ? (
                  <p className="text-xs text-slate-400">No localized scripts stored yet.</p>
                ) : (
                  <div className="space-y-3">
                    {stories.map((st) => (
                      <div key={st.id} className="rounded-xl bg-[#070b15] border border-slate-800 p-4 space-y-2">
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-semibold text-[#f5f2eb]">{st.title}</span>
                          <span className="uppercase font-mono-code px-2 py-0.5 rounded bg-[#d4af37]/15 text-[#e7c868]">
                            {st.language} · v{st.version}
                          </span>
                        </div>
                        <p className="text-xs text-slate-300 whitespace-pre-wrap line-clamp-4">
                          {st.screenplay_markdown}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              <section className="surface-panel rounded-2xl p-6 space-y-3">
                <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                  Timed Subtitles ({subtitles.length})
                </h2>
                {subtitles.length === 0 ? (
                  <p className="text-xs text-slate-400">No subtitle tracks generated yet.</p>
                ) : (
                  <div className="space-y-3">
                    {subtitles.map((sub) => (
                      <div key={sub.id} className="rounded-xl bg-[#070b15] border border-slate-800 p-4 space-y-2">
                        <div className="flex items-center justify-between text-xs">
                          <span className="uppercase font-mono-code text-[#e7c868]">
                            {sub.language} · .{sub.format}
                          </span>
                          {sub.gcs_uri && (
                            <span className="text-[11px] font-mono-code text-slate-400 truncate max-w-xs">
                              {sub.gcs_uri}
                            </span>
                          )}
                        </div>
                        <pre className="text-[11px] font-mono-code text-slate-300 whitespace-pre-wrap max-h-40 overflow-y-auto">
                          {sub.content}
                        </pre>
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
