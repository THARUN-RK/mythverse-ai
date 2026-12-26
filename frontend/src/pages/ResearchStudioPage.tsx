import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { BookOpen, Compass, Loader2, Plus, Sparkles } from 'lucide-react';
import { ApiError } from '../api/client';
import { fetchProjects } from '../api/projects';
import {
  addStorySource,
  fetchProjectStories,
  generateStoryWithAgents,
} from '../api/stories';
import { AppShell } from '../components/layout/AppShell';
import {
  SOURCE_CLASSIFICATION_LABELS,
  type Project,
  type SourceClassification,
  type Story,
  type StorySource,
} from '../types';

const TIER_STYLES: Record<SourceClassification, string> = {
  primary_scripture: 'bg-emerald-950/60 text-emerald-300 border-emerald-500/40',
  traditional_interpretation: 'bg-sky-950/60 text-sky-300 border-sky-500/40',
  regional_retelling: 'bg-amber-950/60 text-amber-300 border-amber-500/40',
  scholarly_interpretation: 'bg-slate-800 text-slate-200 border-slate-600',
  creative_fictional_addition: 'bg-rose-950/60 text-rose-300 border-rose-500/40',
};

export function ResearchStudioPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState('');
  const [stories, setStories] = useState<Story[]>([]);
  const [sources, setSources] = useState<StorySource[]>([]);
  const [loading, setLoading] = useState(true);

  const [customInstructions, setCustomInstructions] = useState('');
  const [useWebGrounding, setUseWebGrounding] = useState(true);
  const [runningAgents, setRunningAgents] = useState(false);

  const [srcTitle, setSrcTitle] = useState('');
  const [srcClass, setSrcClass] = useState<SourceClassification>('primary_scripture');
  const [srcRef, setSrcRef] = useState('');
  const [srcSummary, setSrcSummary] = useState('');
  const [addingSource, setAddingSource] = useState(false);

  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const reloadProjectResearch = useCallback(async (projectId: string) => {
    if (!projectId) return;
    const res = await fetchProjectStories(projectId);
    setStories(res.stories);
    setSources(res.sources);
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
    fetchProjectStories(selectedProjectId)
      .then((res) => {
        if (!active) return;
        setStories(res.stories);
        setSources(res.sources);
      })
      .catch(() => null);
    return () => {
      active = false;
    };
  }, [selectedProjectId]);

  const handleRunLangGraph = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedProjectId) return;
    setError(null);
    setNotice(null);
    setRunningAgents(true);

    try {
      const created = await generateStoryWithAgents({
        project_id: selectedProjectId,
        custom_instructions: customInstructions.trim() || undefined,
        use_web_grounding: useWebGrounding,
      });
      setCustomInstructions('');
      setNotice(`Generated Story v${created.version} with ${created.sources.length} classified citations.`);
      await reloadProjectResearch(selectedProjectId);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Failed to execute Research & Story agents.');
    } finally {
      setRunningAgents(false);
    }
  };

  const handleAddCitation = async (e: FormEvent) => {
    e.preventDefault();
    if (stories.length === 0) return;
    setError(null);
    setAddingSource(true);
    try {
      await addStorySource(stories[0].id, {
        source_title: srcTitle,
        classification: srcClass,
        citation_reference: srcRef.trim() || undefined,
        excerpt_summary: srcSummary,
      });
      setSrcTitle('');
      setSrcRef('');
      setSrcSummary('');
      await reloadProjectResearch(selectedProjectId);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Unable to save citation.');
    } finally {
      setAddingSource(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-8">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#e7c868]">
            LangGraph Research & Story Pipeline
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#f5f2eb] mt-1">
            Research Studio
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Research mythology topics with strict source classification separating primary scripture from traditional, regional, scholarly, and creative layers.
          </p>
        </div>

        {error && (
          <div role="alert" className="rounded-xl bg-rose-950/45 border border-rose-500/40 p-4 text-xs text-rose-200">
            {error}
          </div>
        )}
        {notice && (
          <div className="rounded-xl bg-emerald-950/40 border border-emerald-500/35 p-4 text-xs text-emerald-200">
            {notice}{' '}
            <Link to="/studio/scripts" className="underline text-[#e7c868]">
              Review in Script Editor
            </Link>
          </div>
        )}

        {loading ? (
          <div className="surface-panel rounded-xl p-8 text-center text-sm text-slate-400">
            Loading Research Studio...
          </div>
        ) : projects.length === 0 ? (
          <div className="surface-panel-gold rounded-xl p-8 text-center space-y-3">
            <p className="text-sm text-slate-300">Create a project on the Main Dashboard first.</p>
            <Link to="/dashboard" className="gold-action-btn inline-flex px-4 py-2 rounded-lg text-xs">
              Go to Dashboard
            </Link>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
            <div className="lg:col-span-2 space-y-6">
              <form onSubmit={handleRunLangGraph} className="surface-panel-gold rounded-2xl p-6 space-y-4">
                <div className="flex items-center gap-2 text-[#e7c868]">
                  <Sparkles className="h-4 w-4" />
                  <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                    Run Research & Story Agents
                  </h2>
                </div>

                <div>
                  <label htmlFor="res-project" className="block text-xs font-medium text-slate-300 mb-1.5">
                    Select Project
                  </label>
                  <select
                    id="res-project"
                    value={selectedProjectId}
                    onChange={(e) => setSelectedProjectId(e.target.value)}
                    className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-sm text-[#f5f2eb]"
                  >
                    {projects.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.title}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="res-notes" className="block text-xs font-medium text-slate-300 mb-1.5">
                    Research & Editorial Guidance (Optional)
                  </label>
                  <textarea
                    id="res-notes"
                    rows={3}
                    value={customInstructions}
                    onChange={(e) => setCustomInstructions(e.target.value)}
                    placeholder="Emphasize specific Parva/Kanda citations or regional narrative tone..."
                    className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3.5 py-2 text-sm text-[#f5f2eb] placeholder-slate-500"
                  />
                </div>

                <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={useWebGrounding}
                    onChange={(e) => setUseWebGrounding(e.target.checked)}
                    className="accent-[#d4af37]"
                  />
                  Enable Gemini Google Search Grounding
                </label>

                <button
                  type="submit"
                  disabled={runningAgents}
                  className="gold-action-btn w-full py-2.5 rounded-lg text-sm inline-flex items-center justify-center gap-2 cursor-pointer"
                >
                  {runningAgents ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Running LangGraph Agents...
                    </>
                  ) : (
                    <>
                      <Compass className="h-4 w-4" />
                      Research & Draft Screenplay
                    </>
                  )}
                </button>
              </form>

              {stories.length > 0 && (
                <form onSubmit={handleAddCitation} className="surface-panel rounded-2xl p-6 space-y-3">
                  <h3 className="font-display text-sm font-semibold text-[#f5f2eb]">
                    Add Manual Source Citation
                  </h3>
                  <input
                    type="text"
                    required
                    value={srcTitle}
                    onChange={(e) => setSrcTitle(e.target.value)}
                    placeholder="Source title (e.g., Valmiki Ramayana)"
                    className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                  />
                  <select
                    value={srcClass}
                    onChange={(e) => setSrcClass(e.target.value as SourceClassification)}
                    className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                  >
                    {(Object.keys(SOURCE_CLASSIFICATION_LABELS) as SourceClassification[]).map((k) => (
                      <option key={k} value={k}>
                        {SOURCE_CLASSIFICATION_LABELS[k]}
                      </option>
                    ))}
                  </select>
                  <input
                    type="text"
                    value={srcRef}
                    onChange={(e) => setSrcRef(e.target.value)}
                    placeholder="Section / Verse reference"
                    className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                  />
                  <textarea
                    required
                    rows={2}
                    value={srcSummary}
                    onChange={(e) => setSrcSummary(e.target.value)}
                    placeholder="Summary of verified excerpt..."
                    className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                  />
                  <button
                    type="submit"
                    disabled={addingSource}
                    className="w-full py-2 rounded-lg text-xs font-medium border border-[#d4af37]/40 text-[#e7c868] hover:bg-[#d4af37]/10 inline-flex items-center justify-center gap-1.5 cursor-pointer"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    {addingSource ? 'Saving...' : 'Add Source Citation'}
                  </button>
                </form>
              )}
            </div>

            <section className="lg:col-span-3 surface-panel rounded-2xl p-6 space-y-4">
              <div className="flex items-center gap-2">
                <BookOpen className="h-4 w-4 text-[#e7c868]" />
                <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                  Verified Source Classification Ledger ({sources.length})
                </h2>
              </div>

              {sources.length === 0 ? (
                <p className="text-xs text-slate-400 py-8 text-center">
                  No source citations recorded for this project yet. Run the Research Agent or draft a script with citations in Script Editor.
                </p>
              ) : (
                <div className="space-y-3">
                  {sources.map((src) => (
                    <div
                      key={src.id}
                      className="rounded-xl bg-[#070b15] border border-slate-800 p-4 space-y-2"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-[#f5f2eb]">{src.source_title}</span>
                        <span
                          className={`text-[10px] font-medium uppercase tracking-wider px-2.5 py-0.5 rounded-full border ${
                            TIER_STYLES[src.classification]
                          }`}
                        >
                          {SOURCE_CLASSIFICATION_LABELS[src.classification]}
                        </span>
                      </div>
                      {src.citation_reference && (
                        <p className="text-[11px] font-mono-code text-[#e7c868]">
                          Reference: {src.citation_reference}
                        </p>
                      )}
                      <p className="text-xs text-slate-300 leading-relaxed">{src.excerpt_summary}</p>
                      {src.source_url && (
                        <a
                          href={src.source_url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-[11px] text-sky-300 hover:underline block truncate"
                        >
                          {src.source_url}
                        </a>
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
