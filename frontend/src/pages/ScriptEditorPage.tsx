import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, FileText, Plus, Save, ShieldCheck } from 'lucide-react';
import { ApiError } from '../api/client';
import { fetchProjects } from '../api/projects';
import {
  approveStory,
  createManualStory,
  fetchProjectStories,
  updateStory,
} from '../api/stories';
import { AppShell } from '../components/layout/AppShell';
import type { Project, SourceClassification, Story } from '../types';

export function ScriptEditorPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState('');
  const [stories, setStories] = useState<Story[]>([]);
  const [selectedStory, setSelectedStory] = useState<Story | null>(null);
  const [loading, setLoading] = useState(true);

  const [creatingNew, setCreatingNew] = useState(false);
  const [title, setTitle] = useState('');
  const [logline, setLogline] = useState('');
  const [screenplay, setScreenplay] = useState('');
  const [moralTakeaway, setMoralTakeaway] = useState('');
  const [citationTitle, setCitationTitle] = useState('');
  const [citationClass, setCitationClass] = useState<SourceClassification>('primary_scripture');
  const [citationSummary, setCitationSummary] = useState('');

  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const populateForm = (story: Story | null) => {
    setSelectedStory(story);
    if (story) {
      setCreatingNew(false);
      setTitle(story.title);
      setLogline(story.logline ?? '');
      setScreenplay(story.screenplay_markdown);
      setMoralTakeaway(story.moral_takeaway ?? '');
    } else {
      setTitle('');
      setLogline('');
      setScreenplay('');
      setMoralTakeaway('');
    }
  };

  const loadStories = useCallback(async (projectId: string, preferredStoryId?: string) => {
    if (!projectId) return;
    const res = await fetchProjectStories(projectId);
    setStories(res.stories);
    if (res.stories.length > 0) {
      const target = preferredStoryId
        ? res.stories.find((s) => s.id === preferredStoryId) ?? res.stories[0]
        : res.stories[0];
      populateForm(target);
    } else {
      populateForm(null);
    }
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
        populateForm(res.stories[0] ?? null);
      })
      .catch(() => null);
    return () => {
      active = false;
    };
  }, [selectedProjectId]);

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedProjectId) return;
    setError(null);
    setNotice(null);
    setSaving(true);

    try {
      if (creatingNew || !selectedStory) {
        const created = await createManualStory({
          project_id: selectedProjectId,
          title,
          logline: logline.trim() || undefined,
          screenplay_markdown: screenplay,
          moral_takeaway: moralTakeaway.trim() || undefined,
          sources:
            citationTitle.trim() && citationSummary.trim()
              ? [
                  {
                    source_title: citationTitle.trim(),
                    classification: citationClass,
                    excerpt_summary: citationSummary.trim(),
                  },
                ]
              : [],
        });
        setCitationTitle('');
        setCitationSummary('');
        setNotice(`Saved screenplay v${created.version}. Review & approve before Scene breakdown.`);
        await loadStories(selectedProjectId, created.id);
      } else {
        const updated = await updateStory(selectedStory.id, {
          title,
          logline: logline.trim() || undefined,
          screenplay_markdown: screenplay,
          moral_takeaway: moralTakeaway.trim() || undefined,
        });
        setNotice('Screenplay updated. Re-approve when ready for Scene breakdown.');
        populateForm(updated);
        await loadStories(selectedProjectId, updated.id);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Failed to save screenplay.');
    } finally {
      setSaving(false);
    }
  };

  const handleApprove = async (approved: boolean) => {
    if (!selectedStory) return;
    setError(null);
    setNotice(null);
    try {
      const res = await approveStory(selectedStory.id, approved);
      populateForm(res);
      setNotice(
        approved
          ? 'Screenplay approved for Scene Breakdown and Video Generation!'
          : 'Screenplay marked as needing revision.'
      );
      await loadStories(selectedProjectId, res.id);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Approval update failed.');
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#e7c868]">
              Human-in-the-Loop Scriptural Gate
            </p>
            <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#f5f2eb] mt-1">
              Script Editor
            </h1>
            <p className="text-sm text-slate-400 mt-1">
              Review AI-drafted or authored screenplays, edit scenes/dialogue, and explicitly approve scripts before downstream scene breakdown.
            </p>
          </div>

          {projects.length > 0 && (
            <div className="flex items-center gap-3">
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
                onClick={() => {
                  populateForm(null);
                  setCreatingNew(true);
                }}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium border border-[#d4af37]/40 text-[#e7c868] hover:bg-[#d4af37]/10 cursor-pointer"
              >
                <Plus className="h-3.5 w-3.5" />
                New Draft
              </button>
            </div>
          )}
        </div>

        {error && (
          <div role="alert" className="rounded-xl bg-rose-950/45 border border-rose-500/40 p-4 text-xs text-rose-200">
            {error}
          </div>
        )}
        {notice && (
          <div className="rounded-xl bg-emerald-950/40 border border-emerald-500/35 p-4 text-xs text-emerald-200">
            {notice}{' '}
            {selectedStory?.is_approved_for_video && (
              <Link to="/studio/scenes" className="underline text-[#e7c868]">
                Continue to Scene Manager
              </Link>
            )}
          </div>
        )}

        {loading ? (
          <div className="surface-panel rounded-xl p-8 text-center text-sm text-slate-400">
            Loading Script Editor...
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
            <aside className="surface-panel rounded-2xl p-4 space-y-2 h-fit">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 px-2 pb-1">
                Script Versions ({stories.length})
              </p>
              {stories.length === 0 ? (
                <p className="text-xs text-slate-500 px-2 py-4">
                  No drafts yet. Create one here or generate via Research Studio.
                </p>
              ) : (
                stories.map((st) => (
                  <button
                    key={st.id}
                    type="button"
                    onClick={() => populateForm(st)}
                    className={`w-full text-left p-3 rounded-xl border transition-colors cursor-pointer ${
                      selectedStory?.id === st.id && !creatingNew
                        ? 'bg-[#d4af37]/12 border-[#d4af37]/45'
                        : 'bg-[#070b15] border-slate-800 hover:border-slate-700'
                    }`}
                  >
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-mono-code text-[#e7c868]">v{st.version}</span>
                      {st.is_approved_for_video ? (
                        <span className="text-[10px] text-emerald-300 inline-flex items-center gap-1">
                          <CheckCircle2 className="h-3 w-3" />
                          Approved
                        </span>
                      ) : (
                        <span className="text-[10px] text-amber-300">Pending Review</span>
                      )}
                    </div>
                    <p className="text-xs font-medium text-[#f5f2eb] mt-1 line-clamp-1">{st.title}</p>
                  </button>
                ))
              )}
            </aside>

            <form onSubmit={handleSave} className="lg:col-span-3 surface-panel-gold rounded-2xl p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-slate-800/80">
                <div className="flex items-center gap-2">
                  <FileText className="h-4 w-4 text-[#e7c868]" />
                  <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                    {creatingNew || !selectedStory ? 'Author New Screenplay Draft' : `Editing Draft v${selectedStory.version}`}
                  </h2>
                </div>

                {selectedStory && !creatingNew && (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => handleApprove(true)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 hover:bg-emerald-500/30 cursor-pointer"
                    >
                      <ShieldCheck className="h-3.5 w-3.5" />
                      Approve for Scene Breakdown
                    </button>
                  </div>
                )}
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">Screenplay Title</label>
                <input
                  type="text"
                  required
                  minLength={3}
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Episode title..."
                  className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3.5 py-2.5 text-sm text-[#f5f2eb]"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">Logline</label>
                <input
                  type="text"
                  value={logline}
                  onChange={(e) => setLogline(e.target.value)}
                  placeholder="One-sentence narrative summary..."
                  className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3.5 py-2 text-sm text-[#f5f2eb]"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Screenplay Markdown
                </label>
                <textarea
                  required
                  minLength={20}
                  rows={10}
                  value={screenplay}
                  onChange={(e) => setScreenplay(e.target.value)}
                  placeholder="## Scene 1: Opening&#10;NARRATOR: ..."
                  className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3.5 py-2.5 text-xs font-mono-code text-[#f5f2eb] leading-relaxed"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">Moral Takeaway</label>
                <input
                  type="text"
                  value={moralTakeaway}
                  onChange={(e) => setMoralTakeaway(e.target.value)}
                  placeholder="Core philosophical or ethical takeaway..."
                  className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3.5 py-2 text-sm text-[#f5f2eb]"
                />
              </div>

              {(creatingNew || !selectedStory) && (
                <div className="rounded-xl bg-[#070b15] border border-slate-800 p-4 space-y-3">
                  <p className="text-xs font-semibold text-[#e7c868]">
                    Initial Primary Source Citation (Recommended)
                  </p>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <input
                      type="text"
                      value={citationTitle}
                      onChange={(e) => setCitationTitle(e.target.value)}
                      placeholder="Source title (e.g., Bhagavad Gita Chapter 2)"
                      className="rounded-lg bg-[#0b1120] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                    />
                    <select
                      value={citationClass}
                      onChange={(e) => setCitationClass(e.target.value as SourceClassification)}
                      className="rounded-lg bg-[#0b1120] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                    >
                      <option value="primary_scripture">Primary Scripture</option>
                      <option value="traditional_interpretation">Traditional Interpretation</option>
                      <option value="regional_retelling">Regional Retelling</option>
                      <option value="scholarly_interpretation">Scholarly Interpretation</option>
                      <option value="creative_fictional_addition">Creative Fictional Addition</option>
                    </select>
                  </div>
                  <input
                    type="text"
                    value={citationSummary}
                    onChange={(e) => setCitationSummary(e.target.value)}
                    placeholder="Brief citation excerpt or justification..."
                    className="w-full rounded-lg bg-[#0b1120] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                  />
                </div>
              )}

              <div className="flex justify-end pt-2">
                <button
                  type="submit"
                  disabled={saving}
                  className="gold-action-btn inline-flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm cursor-pointer"
                >
                  <Save className="h-4 w-4" />
                  {saving ? 'Saving...' : creatingNew || !selectedStory ? 'Save New Screenplay' : 'Save Changes'}
                </button>
              </div>
            </form>
          </div>
        )}
      </div>
    </AppShell>
  );
}
