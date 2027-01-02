import { useCallback, useEffect, useState } from 'react';
import { Activity, DollarSign, Film, FolderKanban, Plus } from 'lucide-react';
import { fetchSystemHealth } from '../api/health';
import { fetchProjects } from '../api/projects';
import { CreateProjectModal } from '../components/dashboard/CreateProjectModal';
import { ProjectCard } from '../components/dashboard/ProjectCard';
import { SystemHealthCard } from '../components/dashboard/SystemHealthCard';
import { AppShell } from '../components/layout/AppShell';
import type { HealthResponse, Project, ProjectListResponse } from '../types';

export function DashboardPage() {
  const [data, setData] = useState<ProjectListResponse | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [projectsError, setProjectsError] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);

  const loadHealth = useCallback(async () => {
    setHealthError(null);
    try {
      const res = await fetchSystemHealth();
      setHealth(res);
    } catch {
      setHealth(null);
      setHealthError('Unable to reach backend /api/health endpoint.');
    }
  }, []);

  const loadProjects = useCallback(async () => {
    setProjectsError(null);
    try {
      const res = await fetchProjects();
      setData(res);
    } catch {
      setProjectsError('Unable to load projects from the backend.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetchSystemHealth()
      .then((res) => {
        if (active) setHealth(res);
      })
      .catch(() => {
        if (active) {
          setHealth(null);
          setHealthError('Unable to reach backend /api/health endpoint.');
        }
      });

    fetchProjects()
      .then((res) => {
        if (active) setData(res);
      })
      .catch(() => {
        if (active) setProjectsError('Unable to load projects from the backend.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const handleCreated = (_created: Project) => {
    loadProjects();
  };

  const summary = data?.summary;
  const projects = data?.projects ?? [];

  return (
    <AppShell onNewProject={() => setModalOpen(true)}>
      <div className="space-y-8">
        {/* Page Header */}
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#e7c868]">
              Production Command Center
            </p>
            <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#f5f2eb] mt-1">
              Main Dashboard
            </h1>
            <p className="text-sm text-slate-400 mt-1">
              Manage mythology projects, monitor database-backed pipelines, and configure multi-language releases.
            </p>
          </div>
        </div>

        {/* Real Database-Backed Summary Metrics */}
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          <div className="surface-panel rounded-xl p-5 flex items-center justify-between">
            <div>
              <p className="text-xs text-slate-400">Total Projects</p>
              <p className="text-2xl font-bold text-[#f5f2eb] mt-1 font-mono-code">
                {loading ? '—' : (summary?.total_projects ?? 0)}
              </p>
            </div>
            <div className="h-10 w-10 rounded-lg bg-[#d4af37]/12 border border-[#d4af37]/30 flex items-center justify-center text-[#e7c868]">
              <FolderKanban className="h-5 w-5" />
            </div>
          </div>

          <div className="surface-panel rounded-xl p-5 flex items-center justify-between">
            <div>
              <p className="text-xs text-slate-400">Active Pipelines</p>
              <p className="text-2xl font-bold text-[#f5f2eb] mt-1 font-mono-code">
                {loading ? '—' : (summary?.active_projects ?? 0)}
              </p>
            </div>
            <div className="h-10 w-10 rounded-lg bg-slate-900 border border-slate-800 flex items-center justify-center text-[#e7c868]">
              <Activity className="h-5 w-5" />
            </div>
          </div>

          <div className="surface-panel rounded-xl p-5 flex items-center justify-between">
            <div>
              <p className="text-xs text-slate-400">Video Jobs Tracked</p>
              <p className="text-2xl font-bold text-[#f5f2eb] mt-1 font-mono-code">
                {loading ? '—' : (summary?.total_video_jobs ?? 0)}
              </p>
            </div>
            <div className="h-10 w-10 rounded-lg bg-slate-900 border border-slate-800 flex items-center justify-center text-[#e7c868]">
              <Film className="h-5 w-5" />
            </div>
          </div>

          <div className="surface-panel rounded-xl p-5 flex items-center justify-between">
            <div>
              <p className="text-xs text-slate-400">Estimated Spend</p>
              <p className="text-2xl font-bold text-[#f5f2eb] mt-1 font-mono-code">
                {loading
                  ? '—'
                  : `$${Number(summary?.total_estimated_cost_usd ?? 0).toFixed(2)}`}
              </p>
            </div>
            <div className="h-10 w-10 rounded-lg bg-slate-900 border border-slate-800 flex items-center justify-center text-[#e7c868]">
              <DollarSign className="h-5 w-5" />
            </div>
          </div>
        </div>

        {/* System Health & Integration Readiness */}
        <SystemHealthCard health={health} error={healthError} onRefresh={loadHealth} />

        {/* Projects Grid */}
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-lg font-semibold text-[#f5f2eb]">
              Your Mythology Projects
            </h2>
            <button
              type="button"
              onClick={() => setModalOpen(true)}
              className="text-xs font-medium text-[#e7c868] hover:underline inline-flex items-center gap-1 cursor-pointer"
            >
              <Plus className="h-3.5 w-3.5" />
              Create Project
            </button>
          </div>

          {projectsError && (
            <div className="rounded-lg bg-rose-950/40 border border-rose-500/30 p-4 text-xs text-rose-200">
              {projectsError}
            </div>
          )}

          {loading ? (
            <div className="surface-panel rounded-xl p-8 text-center text-sm text-slate-400">
              Loading projects from PostgreSQL...
            </div>
          ) : projects.length === 0 ? (
            <div className="surface-panel-gold rounded-xl p-10 text-center space-y-4">
              <h3 className="font-display text-lg font-semibold text-[#f5f2eb]">
                No Mythology Projects Yet
              </h3>
              <p className="text-sm text-slate-400 max-w-md mx-auto">
                Start Workflow Step 1 by creating your first Mahabharata, Ramayana, Shiva, Vishnu,
                Bhagavad Gita, or forgotten Indian legend video project.
              </p>
              <button
                id="empty-state-create-project-btn"
                type="button"
                onClick={() => setModalOpen(true)}
                className="gold-action-btn inline-flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm cursor-pointer"
              >
                <Plus className="h-4 w-4" />
                Create First Project
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
              {projects.map((project) => (
                <ProjectCard key={project.id} project={project} />
              ))}
            </div>
          )}
        </section>
      </div>

      <CreateProjectModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onCreated={handleCreated}
      />
    </AppShell>
  );
}
