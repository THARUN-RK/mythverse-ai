import { useEffect, useState } from 'react';
import { DollarSign, ShieldAlert } from 'lucide-react';
import { ApiError } from '../api/client';
import { fetchCostMonitoring } from '../api/video';
import { AppShell } from '../components/layout/AppShell';
import type { CostMonitoringResponse } from '../types';

export function CostMonitoringPage() {
  const [costData, setCostData] = useState<CostMonitoringResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchCostMonitoring()
      .then((res) => {
        if (active) setCostData(res);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof ApiError ? err.detail : 'Unable to load cost monitoring data.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <AppShell>
      <div className="space-y-8">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#e7c868]">
            Usage & Spend Guardrails
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#f5f2eb] mt-1">
            Cost Monitoring
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Real-time spend tracking from PostgreSQL <code className="font-mono-code">usage_records</code> and per-project cost caps.
          </p>
        </div>

        {error && (
          <div className="rounded-xl bg-rose-950/40 border border-rose-500/40 p-4 text-xs text-rose-200">
            {error}
          </div>
        )}

        {loading ? (
          <div className="surface-panel rounded-xl p-8 text-center text-sm text-slate-400">
            Loading usage ledger...
          </div>
        ) : (
          costData && (
            <>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="surface-panel-gold rounded-xl p-5 flex items-center justify-between">
                  <div>
                    <p className="text-xs text-slate-400">Total Estimated Spend</p>
                    <p className="text-2xl font-bold font-mono-code text-[#f5f2eb] mt-1">
                      ${Number(costData.total_estimated_cost_usd).toFixed(4)}
                    </p>
                  </div>
                  <DollarSign className="h-6 w-6 text-[#e7c868]" />
                </div>

                <div className="surface-panel rounded-xl p-5 flex items-center justify-between">
                  <div>
                    <p className="text-xs text-slate-400">Combined Project Cost Caps</p>
                    <p className="text-2xl font-bold font-mono-code text-[#f5f2eb] mt-1">
                      ${Number(costData.total_cost_limit_usd).toFixed(2)}
                    </p>
                  </div>
                  <ShieldAlert className="h-6 w-6 text-[#e7c868]" />
                </div>
              </div>

              <section className="surface-panel rounded-xl p-6 space-y-4">
                <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                  Per-Project Budget Utilization
                </h2>
                {costData.projects.length === 0 ? (
                  <p className="text-xs text-slate-400">No projects found.</p>
                ) : (
                  <div className="space-y-3">
                    {costData.projects.map((p) => {
                      const spent = Number(p.estimated_cost_usd);
                      const limit = Math.max(Number(p.cost_limit_usd), 0.01);
                      const pct = Math.min(100, Math.round((spent / limit) * 100));
                      return (
                        <div
                          key={p.project_id}
                          className="rounded-lg bg-[#070b15] border border-slate-800 p-4 space-y-2"
                        >
                          <div className="flex items-center justify-between text-xs">
                            <span className="font-medium text-slate-200">{p.project_title}</span>
                            <span className="font-mono-code text-slate-300">
                              ${spent.toFixed(2)} / ${limit.toFixed(2)} ({pct}%)
                            </span>
                          </div>
                          <div className="h-2 rounded-full bg-slate-900 overflow-hidden">
                            <div
                              className="h-full bg-[#d4af37]"
                              style={{ width: `${pct}%` }}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </section>

              <section className="surface-panel rounded-xl p-6 space-y-4">
                <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                  Usage Audit Ledger
                </h2>
                {costData.records.length === 0 ? (
                  <p className="text-xs text-slate-400">
                    No AI or cloud operations billed yet.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-800 text-slate-400">
                        <tr>
                          <th className="py-2 pr-4">Service</th>
                          <th className="py-2 pr-4">Operation</th>
                          <th className="py-2 pr-4">Model</th>
                          <th className="py-2 pr-4">Units</th>
                          <th className="py-2 pr-4">Est. Cost</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800/70">
                        {costData.records.map((rec) => (
                          <tr key={rec.id} className="text-slate-200">
                            <td className="py-2.5 pr-4 font-mono-code">{rec.service_name}</td>
                            <td className="py-2.5 pr-4">{rec.operation_type}</td>
                            <td className="py-2.5 pr-4 font-mono-code">{rec.model_id ?? '—'}</td>
                            <td className="py-2.5 pr-4 font-mono-code">
                              {rec.units} {rec.unit_label}
                            </td>
                            <td className="py-2.5 pr-4 font-mono-code text-[#e7c868]">
                              ${Number(rec.estimated_cost_usd).toFixed(4)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>
            </>
          )
        )}
      </div>
    </AppShell>
  );
}
