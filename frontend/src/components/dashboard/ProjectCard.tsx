import { Link } from 'react-router-dom';
import { ArrowRight, Clock, Film, Globe2 } from 'lucide-react';
import { FORMAT_LABELS, TOPIC_LABELS, type Project } from '../../types';

interface ProjectCardProps {
  project: Project;
}

export function ProjectCard({ project }: ProjectCardProps) {
  return (
    <Link
      to={`/projects/${project.id}`}
      className="surface-panel hover:border-[#d4af37]/40 transition-colors rounded-xl p-5 flex flex-col justify-between gap-4 group"
    >
      <div className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-[#d4af37]/12 text-[#e7c868] border border-[#d4af37]/30">
            {TOPIC_LABELS[project.topic_category]}
          </span>
          <span className="text-[11px] font-mono-code uppercase px-2 py-0.5 rounded bg-slate-900 text-slate-300 border border-slate-800">
            {project.status.replace('_', ' ')}
          </span>
        </div>

        <div>
          <h3 className="text-base font-semibold text-[#f5f2eb] group-hover:text-[#e7c868] transition-colors line-clamp-1">
            {project.title}
          </h3>
          <p className="mt-1 text-xs text-slate-400 line-clamp-2 leading-relaxed">
            {project.topic_query}
          </p>
        </div>
      </div>

      <div className="space-y-3 pt-3 border-t border-slate-800/70">
        <div className="flex flex-wrap items-center gap-3 text-xs text-slate-300">
          <span className="inline-flex items-center gap-1">
            <Film className="h-3.5 w-3.5 text-slate-400" />
            {FORMAT_LABELS[project.video_format]}
          </span>
          <span className="inline-flex items-center gap-1">
            <Clock className="h-3.5 w-3.5 text-slate-400" />
            {project.target_duration_seconds}s
          </span>
          <span className="inline-flex items-center gap-1 uppercase font-mono-code text-[11px]">
            <Globe2 className="h-3.5 w-3.5 text-slate-400" />
            {project.target_languages.join(' · ')}
          </span>
        </div>

        <div className="flex items-center justify-between text-xs">
          <span className="text-slate-400">
            Workflow Step <strong className="text-slate-200">{project.current_step}</strong> / 15
          </span>
          <span className="inline-flex items-center gap-1 text-[#e7c868] font-medium">
            Open Workspace
            <ArrowRight className="h-3.5 w-3.5 group-hover:translate-x-0.5 transition-transform" />
          </span>
        </div>
      </div>
    </Link>
  );
}
