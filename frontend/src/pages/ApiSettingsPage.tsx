import { useEffect, useState } from 'react';
import { CheckCircle2, Clock, ShieldCheck } from 'lucide-react';
import { ApiError } from '../api/client';
import { fetchApiSettings } from '../api/video';
import { AppShell } from '../components/layout/AppShell';
import type { ApiSettingsResponse } from '../types';

export function ApiSettingsPage() {
  const [settings, setSettings] = useState<ApiSettingsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchApiSettings()
      .then((res) => {
        if (active) setSettings(res);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof ApiError ? err.detail : 'Unable to fetch provider settings.');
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
      <div className="max-w-4xl space-y-8">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#e7c868]">
            ADC & Secret-Safe Environment
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#f5f2eb] mt-1">
            API & Model Settings
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Inspect active Vertex AI Veo models, region bindings, and cloud pipeline readiness. Credentials are never exposed to the browser.
          </p>
        </div>

        {error && (
          <div className="rounded-xl bg-rose-950/40 border border-rose-500/40 p-4 text-xs text-rose-200">
            {error}
          </div>
        )}

        {loading ? (
          <div className="surface-panel rounded-xl p-8 text-center text-sm text-slate-400">
            Loading provider status...
          </div>
        ) : (
          settings && (
            <div className="space-y-6">
              <section className="surface-panel-gold rounded-xl p-6 space-y-4">
                <div className="flex items-center gap-2 text-[#e7c868]">
                  <ShieldCheck className="h-5 w-5" />
                  <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                    Google Veo & Cloud Readiness
                  </h2>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {[
                    ['Google Cloud Project Configured', settings.readiness.google_cloud_project],
                    ['Private Cloud Storage Bucket', settings.readiness.gcs_bucket],
                    ['Cloud Tasks Async Dispatcher', settings.readiness.cloud_tasks],
                    ['Vertex AI Veo Pipeline Ready', settings.readiness.veo_ready],
                    ['Gemini Research & Story Key', settings.readiness.gemini_api],
                    ['YouTube Data API OAuth2', Boolean(settings.readiness.youtube_oauth)],
                  ].map(([label, ready]) => (
                    <div
                      key={String(label)}
                      className="flex items-center justify-between px-3.5 py-2.5 rounded-lg bg-[#070b15] border border-slate-800"
                    >
                      <span className="text-xs text-slate-300">{label}</span>
                      {ready ? (
                        <span className="inline-flex items-center gap-1 text-xs text-emerald-300">
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Ready
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-xs text-amber-300">
                          <Clock className="h-3.5 w-3.5" />
                          Not Configured
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              </section>

              <section className="surface-panel rounded-xl p-6 space-y-4">
                <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                  Active Pipeline Configuration
                </h2>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                  <div className="rounded-lg bg-[#070b15] border border-slate-800 p-3.5">
                    <span className="text-slate-400 block">Default Veo Model</span>
                    <code className="font-mono-code text-[#e7c868] mt-1 block">
                      {settings.active_veo_model_id}
                    </code>
                  </div>
                  <div className="rounded-lg bg-[#070b15] border border-slate-800 p-3.5">
                    <span className="text-slate-400 block">Cloud Region</span>
                    <code className="font-mono-code text-slate-100 mt-1 block">
                      {settings.gcp_region}
                    </code>
                  </div>
                  <div className="rounded-lg bg-[#070b15] border border-slate-800 p-3.5">
                    <span className="text-slate-400 block">Cloud Tasks Queue</span>
                    <code className="font-mono-code text-slate-100 mt-1 block">
                      {settings.cloud_tasks_queue}
                    </code>
                  </div>
                  <div className="rounded-lg bg-[#070b15] border border-slate-800 p-3.5">
                    <span className="text-slate-400 block">Default Project Budget Cap</span>
                    <code className="font-mono-code text-slate-100 mt-1 block">
                      ${settings.default_project_cost_limit_usd.toFixed(2)} USD
                    </code>
                  </div>
                </div>

                <div>
                  <span className="text-xs text-slate-400 block mb-2">
                    Selectable Veo Models
                  </span>
                  <div className="flex flex-wrap gap-2">
                    {settings.supported_veo_models.map((m) => (
                      <span
                        key={m}
                        className={`px-3 py-1.5 rounded-lg text-xs font-mono-code border ${
                          m === settings.active_veo_model_id
                            ? 'bg-[#d4af37]/15 border-[#d4af37]/40 text-[#e7c868]'
                            : 'bg-[#070b15] border-slate-800 text-slate-300'
                        }`}
                      >
                        {m}
                      </span>
                    ))}
                  </div>
                </div>
              </section>
            </div>
          )
        )}
      </div>
    </AppShell>
  );
}
