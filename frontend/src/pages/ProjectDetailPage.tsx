import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, Circle, Trash2 } from 'lucide-react';
import { ApiError } from '../api/client';
import { deleteProject, fetchProjectDetail } from '../api/projects';
import { AppShell } from '../components/layout/AppShell';
import { FORMAT_LABELS, LANGUAGE_LABELS, TOPIC_LABELS, type ProjectDetail } from '../types';

const WORKFLOW_STEPS = [
  { step: 1, title: 'Create Mythology Project', phase: 'Phase 1 (Active)' },
  { step: 2, title: 'Research Agent & Source Citations', phase: 'Phase 3' },
  { step: 3, title: 'Story Agent Original Screenplay', phase: 'Phase 3' },
  { step: 4, title: 'Translation Agent (EN / HI / KN)', phase: 'Phase 4' },
  { step: 5, title: 'Scene Agent Breakdown', phase: 'Phase 3' },
  { step: 6, title: 'Character Agent Profiles & Iconography', phase: 'Phase 3' },
  { step: 7, title: 'Image Agent Scene Reference Frames', phase: 'Phase 3' },
  { step: 8, title: 'Video Agent Veo Prompt Submission', phase: 'Phase 2' },
  { step: 9, title: 'Async Veo Clip Generation & Polling', phase: 'Phase 2' },
  { step: 10, title: 'Cloud Storage Clip Archival', phase: 'Phase 2' },
  { step: 11, title: 'Voice Agent Multilingual Narration', phase: 'Phase 4' },
  { step: 12, title: 'FFmpeg Editing & Subtitle Assembly', phase: 'Phase 4' },
  { step: 13, title: 'Quality Agent Verification', phase: 'Phase 5' },
  { step: 14, title: 'Creator Preview & Approval Gate', phase: 'Phase 5' },
  { step: 15, title: 'Publishing Agent YouTube Upload', phase: 'Phase 5' },
];

export function ProjectDetailPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();

  const [project, setProject] = useState<ProjectDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    if (!projectId) return;
    let active = true;
    fetchProjectDetail(projectId)
      .then((res) => {
        if (active) {
          setProject(res);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) {
          if (err instanceof ApiError) {
            setError(err.detail);
          } else {
            setError('Unable to load project details.');
          }
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  const handleDelete = async () => {
    if (!projectId || !window.confirm('Delete this project and all associated records permanently?')) {
      return;
    }
    setDeleting(true);
    try {
      await deleteProject(projectId);
      navigate('/projects');
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Failed to delete project.');
      setDeleting(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex items-center justify-between gap-4">
          <Link
            to="/dashboard"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-300 hover:text-[#e7c868]"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Dashboard
          </Link>

          {project && (
            <button
              type="button"
              disabled={deleting}
              onClick={handleDelete}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-rose-300 border border-rose-500/30 hover:bg-rose-950/50 cursor-pointer"
            >
              <Trash2 className="h-3.5 w-3.5" />
              {deleting ? 'Deleting...' : 'Delete Project'}
            </button>
          )}
        </div>

        {loading && (
          <div className="surface-panel rounded-xl p-8 text-center text-sm text-slate-400">
            Loading project record...
          </div>
        )}

        {error && (
          <div className="rounded-xl bg-rose-950/40 border border-rose-500/40 p-6 text-sm text-rose-200">
            {error}
          </div>
        )}

        {project && (
          <>
            <section className="surface-panel-gold rounded-2xl p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <span className="text-xs font-medium px-3 py-1 rounded-full bg-[#d4af37]/15 text-[#e7c868] border border-[#d4af37]/35">
                  {TOPIC_LABELS[project.topic_category]}
                </span>
                <span className="text-xs font-mono-code text-slate-400">ID: {project.id}</span>
              </div>

              <div>
                <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#f5f2eb]">
                  {project.title}
                </h1>
                <p className="text-sm text-slate-300 mt-2 leading-relaxed">{project.topic_query}</p>
                {project.description && (
                  <p className="text-xs text-slate-400 mt-2">{project.description}</p>
                )}
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-4 border-t border-slate-800/80 text-xs">
                <div>
                  <span className="text-slate-400 block">Video Format</span>
                  <span className="text-slate-100 font-medium mt-0.5 block">
                    {FORMAT_LABELS[project.video_format]}
                  </span>
                </div>
                <div>
                  <span className="text-slate-400 block">Target Languages</span>
                  <span className="text-slate-100 font-medium mt-0.5 block">
                    {project.target_languages.map((l) => LANGUAGE_LABELS[l] || l).join(', ')}
                  </span>
                </div>
                <div>
                  <span className="text-slate-400 block">Target Duration</span>
                  <span className="text-slate-100 font-mono-code mt-0.5 block">
                    {project.target_duration_seconds}s
                  </span>
                </div>
                <div>
                  <span className="text-slate-400 block">Budget / Spend</span>
                  <span className="text-slate-100 font-mono-code mt-0.5 block">
                    ${Number(project.estimated_cost_usd).toFixed(2)} / $
                    {Number(project.cost_limit_usd).toFixed(2)}
                  </span>
                </div>
              </div>
            </section>

            {/* Real Database Entity Counts */}
            <section className="surface-panel rounded-xl p-6 space-y-4">
              <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                PostgreSQL Pipeline Artifact Counts
              </h2>
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
                {[
                  ['Stories', project.counts.stories],
                  ['Source Citations', project.counts.story_sources],
                  ['Scenes', project.counts.scenes],
                  ['Characters', project.counts.characters],
                  ['Video Jobs', project.counts.video_jobs],
                  ['Rendered Videos', project.counts.generated_videos],
                  ['Narrations', project.counts.narrations],
                  ['Subtitles', project.counts.subtitles],
                  ['Publishing Jobs', project.counts.publishing_jobs],
                ].map(([label, count]) => (
                  <div
                    key={String(label)}
                    className="rounded-lg bg-[#070b15] border border-slate-800/80 p-3"
                  >
                    <span className="text-[11px] text-slate-400 block">{label}</span>
                    <span className="text-lg font-mono-code font-semibold text-[#f5f2eb]">
                      {count}
                    </span>
                  </div>
                ))}
              </div>
            </section>

            {/* 15-Step Workflow Progress */}
            <section className="surface-panel rounded-xl p-6 space-y-4">
              <div>
                <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                  15-Step Production Pipeline
                </h2>
                <p className="text-xs text-slate-400 mt-0.5">
                  Step 1 is persisted. Steps 2–15 activate progressively across Phases 2–5.
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2.5">
                {WORKFLOW_STEPS.map((item) => {
                  const completed = item.step <= project.current_step;
                  return (
                    <div
                      key={item.step}
                      className={`flex items-start gap-2.5 p-3 rounded-lg border ${
                        completed
                          ? 'bg-[#d4af37]/10 border-[#d4af37]/35'
                          : 'bg-[#070b15] border-slate-800/80'
                      }`}
                    >
                      {completed ? (
                        <CheckCircle2 className="h-4 w-4 text-[#e7c868] shrink-0 mt-0.5" />
                      ) : (
                        <Circle className="h-4 w-4 text-slate-600 shrink-0 mt-0.5" />
                      )}
                      <div className="min-w-0">
                        <p className="text-xs font-medium text-[#f5f2eb]">
                          Step {item.step}: {item.title}
                        </p>
                        <p className="text-[11px] text-slate-400 mt-0.5">{item.phase}</p>
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>
          </>
        )}
      </div>
    </AppShell>
  );
}
