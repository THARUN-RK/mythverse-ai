import { CheckCircle2, Clock, Database, ServerCrash } from 'lucide-react';
import type { HealthResponse } from '../../types';

interface SystemHealthCardProps {
  health: HealthResponse | null;
  error: string | null;
  onRefresh: () => void;
}

export function SystemHealthCard({ health, error, onRefresh }: SystemHealthCardProps) {
  const checks = [
    {
      label: 'PostgreSQL Database',
      ready: Boolean(health?.checks.postgres),
      activeText: 'Connected',
      pendingText: 'Disconnected',
    },
    {
      label: 'Google Cloud Project',
      ready: Boolean(health?.checks.google_cloud_project),
      activeText: 'Configured',
      pendingText: 'Pending Config',
    },
    {
      label: 'Cloud Storage Media Bucket',
      ready: Boolean(health?.checks.gcs_bucket),
      activeText: 'Bucket Configured',
      pendingText: 'Needs GCS Bucket',
    },
    {
      label: 'Cloud Tasks & Vertex AI Veo',
      ready: Boolean(health?.checks.veo_ready),
      activeText: 'Ready',
      pendingText: 'Needs Upgrade & Config',
    },
    {
      label: 'Gemini Research & Story API',
      ready: Boolean(health?.checks.gemini_api),
      activeText: 'Key Present',
      pendingText: 'Scheduled Phase 3',
    },
  ];

  return (
    <section className="surface-panel rounded-xl p-5">
      <div className="flex items-start justify-between gap-4 mb-4">
        <div className="flex items-center gap-2.5">
          <div className="h-9 w-9 rounded-lg bg-slate-900 border border-slate-800 flex items-center justify-center text-[#e7c868]">
            {error ? <ServerCrash className="h-4 w-4 text-rose-400" /> : <Database className="h-4 w-4" />}
          </div>
          <div>
            <h2 className="text-sm font-semibold text-[#f5f2eb]">System & Integration Readiness</h2>
            <p className="text-xs text-slate-400">
              Live probe from <code className="font-mono-code text-slate-300">/api/health</code>
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          className="text-xs text-[#e7c868] hover:text-[#f5f2eb] px-2.5 py-1 rounded border border-[#d4af37]/30 hover:bg-[#d4af37]/10 transition-colors cursor-pointer"
        >
          Refresh
        </button>
      </div>

      {error ? (
        <div className="rounded-lg bg-rose-950/40 border border-rose-500/30 p-3 text-xs text-rose-200">
          {error}
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {checks.map((item) => (
            <div
              key={item.label}
              className="flex items-center justify-between gap-2 px-3 py-2.5 rounded-lg bg-[#070b15] border border-slate-800/80"
            >
              <span className="text-xs text-slate-300">{item.label}</span>
              {item.ready ? (
                <span className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-300">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  {item.activeText}
                </span>
              ) : (
                <span
                  className={`inline-flex items-center gap-1 text-[11px] font-medium ${
                    item.label === 'PostgreSQL Database' && health?.database === 'disconnected'
                      ? 'text-rose-400'
                      : 'text-amber-300/90'
                  }`}
                >
                  <Clock className="h-3.5 w-3.5" />
                  {item.pendingText}
                </span>
              )}
            </div>
          ))}
        </div>
      )}

      {health && (
        <div className="mt-4 pt-3 border-t border-slate-800/70 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
          <span>
            Configured Veo Model:{' '}
            <code className="font-mono-code text-slate-200">{health.veo_model_id}</code>
          </span>
          <span className="font-mono-code">
            Env: {health.environment} · Phase {health.phase}
          </span>
        </div>
      )}
    </section>
  );
}
