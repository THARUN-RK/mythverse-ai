import { useCallback, useEffect, useMemo, useState } from 'react';
import { Search } from 'lucide-react';
import { fetchProjects } from '../api/projects';
import { CreateProjectModal } from '../components/dashboard/CreateProjectModal';
import { ProjectCard } from '../components/dashboard/ProjectCard';
import { AppShell } from '../components/layout/AppShell';
import { TOPIC_LABELS, type Project, type TopicCategory } from '../types';

export function ProjectsLibraryPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [topicFilter, setTopicFilter] = useState<TopicCategory | 'all'>('all');
  const [modalOpen, setModalOpen] = useState(false);

  const load = useCallback(async () => {
    try {
      const res = await fetchProjects();
      setProjects(res.projects);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetchProjects()
      .then((res) => {
        if (active) setProjects(res.projects);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const filtered = useMemo(() => {
    return projects.filter((p) => {
      const matchesTopic = topicFilter === 'all' || p.topic_category === topicFilter;
      const q = search.trim().toLowerCase();
      const matchesQuery =
        !q ||
        p.title.toLowerCase().includes(q) ||
        p.topic_query.toLowerCase().includes(q);
      return matchesTopic && matchesQuery;
    });
  }, [projects, search, topicFilter]);

  return (
    <AppShell onNewProject={() => setModalOpen(true)}>
      <div className="space-y-6">
        <div>
          <h1 className="font-display text-2xl font-bold text-[#f5f2eb]">Project Library</h1>
          <p className="text-sm text-slate-400 mt-1">
            Browse and filter all mythology video projects stored in your workspace.
          </p>
        </div>

        <div className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="h-4 w-4 text-slate-500 absolute left-3.5 top-3" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by title or episode focus..."
              className="w-full rounded-lg bg-[#0b1120] border border-slate-800 pl-10 pr-3.5 py-2.5 text-sm text-[#f5f2eb] placeholder-slate-500 focus:outline-none focus:border-[#d4af37]/60"
            />
          </div>

          <select
            value={topicFilter}
            onChange={(e) => setTopicFilter(e.target.value as TopicCategory | 'all')}
            className="rounded-lg bg-[#0b1120] border border-slate-800 px-3.5 py-2.5 text-sm text-[#f5f2eb] focus:outline-none focus:border-[#d4af37]/60"
          >
            <option value="all">All Mythology Domains</option>
            {(Object.keys(TOPIC_LABELS) as TopicCategory[]).map((key) => (
              <option key={key} value={key}>
                {TOPIC_LABELS[key]}
              </option>
            ))}
          </select>
        </div>

        {loading ? (
          <div className="surface-panel rounded-xl p-8 text-center text-sm text-slate-400">
            Loading library...
          </div>
        ) : filtered.length === 0 ? (
          <div className="surface-panel rounded-xl p-8 text-center text-sm text-slate-400">
            No matching projects found.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {filtered.map((project) => (
              <ProjectCard key={project.id} project={project} />
            ))}
          </div>
        )}
      </div>

      <CreateProjectModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onCreated={() => load()}
      />
    </AppShell>
  );
}
