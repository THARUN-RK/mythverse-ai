import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Film,
  Globe2,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { fetchSystemHealth } from '../api/health';
import { useAuth } from '../context/auth-context';
import type { HealthResponse } from '../types';

const DOMAINS = [
  'Mahabharata',
  'Ramayana',
  'Lord Shiva',
  'Lord Vishnu',
  'Bhagavad Gita',
  'Indian Mythology',
  'Forgotten Indian Legends',
  'Mythological Moral Stories',
];

const SOURCE_TIERS = [
  {
    title: 'Primary Scriptures',
    desc: 'Direct verse and episode citations from foundational Sanskrit texts.',
  },
  {
    title: 'Traditional & Regional Retellings',
    desc: 'Clearly tagged commentaries, Puranic traditions, and regional oral lineages.',
  },
  {
    title: 'Scholarly & Creative Additions',
    desc: 'Explicitly separated historical analysis and cinematic bridging narration.',
  },
];

export function LandingPage() {
  const { user } = useAuth();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthFailed, setHealthFailed] = useState(false);

  useEffect(() => {
    fetchSystemHealth()
      .then((data) => {
        setHealth(data);
        setHealthFailed(data.status !== 'healthy');
      })
      .catch(() => {
        setHealth(null);
        setHealthFailed(true);
      });
  }, []);

  return (
    <div className="min-h-screen bg-[#060911] text-[#f5f2eb]">
      {/* Top Navigation */}
      <header className="border-b border-slate-800/70 bg-[#060911]/85 backdrop-blur-md sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <span className="h-8 w-8 rounded-lg bg-[#d4af37]/15 border border-[#d4af37]/40 flex items-center justify-center text-[#e7c868]">
              <BookOpen className="h-4 w-4" />
            </span>
            <span className="font-display text-base font-semibold tracking-wider text-[#f5f2eb]">
              MYTHVERSE AI
            </span>
          </div>

          <div className="flex items-center gap-4">
            <div className="hidden sm:flex items-center gap-2 text-xs text-slate-300 px-3 py-1.5 rounded-full bg-[#0b1120] border border-slate-800">
              <span
                className={`h-2 w-2 rounded-full ${
                  health?.status === 'healthy'
                    ? 'bg-emerald-400'
                    : healthFailed
                      ? 'bg-rose-400'
                      : 'bg-amber-400'
                }`}
              />
              <span>
                {health?.status === 'healthy'
                  ? 'Backend & PostgreSQL Online'
                  : health
                    ? 'Backend Degraded (DB Offline)'
                    : healthFailed
                      ? 'Backend Unreachable'
                      : 'Connecting...'}
              </span>
            </div>

            {user ? (
              <Link
                to="/dashboard"
                className="gold-action-btn px-4 py-2 rounded-lg text-xs sm:text-sm inline-flex items-center gap-1.5"
              >
                Open Studio
                <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <Link
                to="/auth"
                className="gold-action-btn px-4 py-2 rounded-lg text-xs sm:text-sm inline-flex items-center gap-1.5"
              >
                Sign In / Get Started
                <ArrowRight className="h-4 w-4" />
              </Link>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-slate-800/70">
        <div className="absolute inset-0">
          <img
            src="/assets/hero-mythverse.jpg"
            alt="Moonlit classical Indian sandstone temples along a quiet sacred river"
            className="w-full h-full object-cover opacity-40"
          />
          <div className="absolute inset-0 bg-gradient-to-r from-[#060911] via-[#060911]/85 to-[#060911]/65" />
          <div className="absolute inset-0 bg-gradient-to-t from-[#060911] via-transparent to-[#060911]/60" />
        </div>

        <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20 sm:py-28">
          <div className="max-w-2xl space-y-6">
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#e7c868]">
              Multilingual Mythology Video Production Studio
            </p>
            <h1 className="font-display text-4xl sm:text-5xl font-bold tracking-wide text-[#f5f2eb] leading-[1.15]">
              Sacred Epics Crafted into Cinematic Films
            </h1>
            <p className="text-base sm:text-lg text-slate-300 leading-relaxed">
              MYTHVERSE AI transforms Indian scripture, epics, and forgotten legends into structured
              screenplays, localized voiceovers, scene-by-scene video clips, and YouTube-ready
              productions in English, Hindi, and Kannada.
            </p>

            <div className="flex flex-wrap items-center gap-4 pt-2">
              <Link
                to={user ? '/dashboard' : '/auth'}
                className="gold-action-btn px-6 py-3 rounded-lg text-sm inline-flex items-center gap-2"
              >
                {user ? 'Go to Dashboard' : 'Launch Your Studio'}
                <ArrowRight className="h-4 w-4" />
              </Link>
              <a
                href="#architecture"
                className="px-5 py-3 rounded-lg text-sm font-medium text-slate-200 bg-[#0b1120]/90 hover:bg-[#11192c] border border-slate-700/80 transition-colors"
              >
                Explore Pipeline
              </a>
            </div>
          </div>
        </div>
      </section>

      {/* Core Capabilities */}
      <section id="architecture" className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 space-y-14">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div className="surface-panel rounded-xl p-6 space-y-3">
            <Globe2 className="h-5 w-5 text-[#e7c868]" />
            <h2 className="text-base font-semibold text-[#f5f2eb]">Tri-Lingual Native Output</h2>
            <p className="text-sm text-slate-400 leading-relaxed">
              Generate synchronized scripts, narrations, and subtitles across{' '}
              <span className="text-slate-200">English</span>,{' '}
              <span className="text-slate-200">Hindi</span>, and{' '}
              <span className="text-slate-200">Kannada</span> from a single verified story graph.
            </p>
          </div>

          <div className="surface-panel rounded-xl p-6 space-y-3">
            <Film className="h-5 w-5 text-[#e7c868]" />
            <h2 className="text-base font-semibold text-[#f5f2eb]">Shorts & Long-Form Cinema</h2>
            <p className="text-sm text-slate-400 leading-relaxed">
              Produce vertical <span className="text-slate-200">9:16 YouTube Shorts</span> or
              widescreen <span className="text-slate-200">16:9 documentaries</span> assembled from
              scene-consistent AI video clips and audio mastering.
            </p>
          </div>

          <div className="surface-panel rounded-xl p-6 space-y-3">
            <ShieldCheck className="h-5 w-5 text-[#e7c868]" />
            <h2 className="text-base font-semibold text-[#f5f2eb]">Scriptural Integrity</h2>
            <p className="text-sm text-slate-400 leading-relaxed">
              Every research claim distinguishes primary scripture from regional retellings and
              creative additions, with mandatory script approval before rendering.
            </p>
          </div>
        </div>

        {/* Domains & Source Classification */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="surface-panel rounded-xl p-6 space-y-4">
            <div className="flex items-center gap-2 text-[#e7c868]">
              <Sparkles className="h-4 w-4" />
              <h2 className="font-display text-lg font-semibold text-[#f5f2eb]">
                Supported Story Domains
              </h2>
            </div>
            <p className="text-sm text-slate-400">
              Every project is anchored to a structured mythology domain and tracked end-to-end.
            </p>
            <div className="flex flex-wrap gap-2.5 pt-1">
              {DOMAINS.map((domain) => (
                <span
                  key={domain}
                  className="px-3 py-1.5 rounded-lg text-xs font-medium bg-[#070b15] text-slate-200 border border-slate-800"
                >
                  {domain}
                </span>
              ))}
            </div>
          </div>

          <div className="surface-panel rounded-xl p-6 space-y-4">
            <div className="flex items-center gap-2 text-[#e7c868]">
              <CheckCircle2 className="h-4 w-4" />
              <h2 className="font-display text-lg font-semibold text-[#f5f2eb]">
                Accuracy & Citation Discipline
              </h2>
            </div>
            <div className="space-y-3">
              {SOURCE_TIERS.map((tier) => (
                <div
                  key={tier.title}
                  className="p-3 rounded-lg bg-[#070b15] border border-slate-800/80"
                >
                  <p className="text-xs font-semibold text-[#e7c868]">{tier.title}</p>
                  <p className="text-xs text-slate-400 mt-0.5">{tier.desc}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
