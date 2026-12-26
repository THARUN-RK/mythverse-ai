import { useState, type FormEvent } from 'react';
import { X } from 'lucide-react';
import { ApiError } from '../../api/client';
import { createProject } from '../../api/projects';
import {
  LANGUAGE_LABELS,
  TOPIC_LABELS,
  type Project,
  type SupportedLanguage,
  type TopicCategory,
  type VideoFormat,
} from '../../types';

interface CreateProjectModalProps {
  open: boolean;
  onClose: () => void;
  onCreated: (project: Project) => void;
}

const ALL_TOPICS = Object.keys(TOPIC_LABELS) as TopicCategory[];
const ALL_LANGUAGES: SupportedLanguage[] = ['en', 'hi', 'kn'];

export function CreateProjectModal({ open, onClose, onCreated }: CreateProjectModalProps) {
  const [title, setTitle] = useState('');
  const [topicCategory, setTopicCategory] = useState<TopicCategory>('mahabharata');
  const [topicQuery, setTopicQuery] = useState('');
  const [description, setDescription] = useState('');
  const [primaryLanguage, setPrimaryLanguage] = useState<SupportedLanguage>('en');
  const [targetLanguages, setTargetLanguages] = useState<SupportedLanguage[]>(['en', 'hi', 'kn']);
  const [videoFormat, setVideoFormat] = useState<VideoFormat>('youtube_shorts_9_16');
  const [durationSeconds, setDurationSeconds] = useState(60);
  const [costLimitUsd, setCostLimitUsd] = useState(10);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const toggleTargetLanguage = (lang: SupportedLanguage) => {
    setTargetLanguages((prev) => {
      if (prev.includes(lang)) {
        if (lang === primaryLanguage || prev.length === 1) return prev;
        return prev.filter((item) => item !== lang);
      }
      return [...prev, lang];
    });
  };

  const handlePrimaryChange = (lang: SupportedLanguage) => {
    setPrimaryLanguage(lang);
    setTargetLanguages((prev) => (prev.includes(lang) ? prev : [lang, ...prev]));
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);

    try {
      const created = await createProject({
        title,
        topic_category: topicCategory,
        topic_query: topicQuery,
        description: description.trim() || undefined,
        primary_language: primaryLanguage,
        target_languages: targetLanguages,
        video_format: videoFormat,
        target_duration_seconds: durationSeconds,
        cost_limit_usd: costLimitUsd,
      });
      setTitle('');
      setTopicQuery('');
      setDescription('');
      onCreated(created);
      onClose();
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.detail);
      } else {
        setError('Unable to create project. Verify the backend server is running.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm">
      <div className="surface-panel-gold rounded-2xl w-full max-w-2xl max-h-[92vh] overflow-y-auto p-6">
        <div className="flex items-center justify-between pb-4 border-b border-slate-800/80">
          <div>
            <h2 className="font-display text-lg font-semibold text-[#f5f2eb]">
              Create Mythology Video Project
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Workflow Step 1 — Persist project blueprint in PostgreSQL
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-slate-400 hover:text-white p-1.5 rounded-lg hover:bg-slate-800/60"
            aria-label="Close modal"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          {error && (
            <div
              role="alert"
              className="rounded-lg bg-rose-950/50 border border-rose-500/40 px-4 py-3 text-xs text-rose-200"
            >
              {error}
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="sm:col-span-2">
              <label htmlFor="project-title" className="block text-xs font-medium text-slate-300 mb-1.5">
                Project Title
              </label>
              <input
                id="project-title"
                type="text"
                required
                minLength={3}
                maxLength={200}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Bhishma's Pratigna on the Banks of Ganga"
                className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3.5 py-2.5 text-sm text-[#f5f2eb] placeholder-slate-500 focus:outline-none focus:border-[#d4af37]/60"
              />
            </div>

            <div>
              <label htmlFor="topic-category" className="block text-xs font-medium text-slate-300 mb-1.5">
                Mythology Domain
              </label>
              <select
                id="topic-category"
                value={topicCategory}
                onChange={(e) => setTopicCategory(e.target.value as TopicCategory)}
                className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3.5 py-2.5 text-sm text-[#f5f2eb] focus:outline-none focus:border-[#d4af37]/60"
              >
                {ALL_TOPICS.map((topic) => (
                  <option key={topic} value={topic}>
                    {TOPIC_LABELS[topic]}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="video-format" className="block text-xs font-medium text-slate-300 mb-1.5">
                Video Aspect Ratio & Format
              </label>
              <select
                id="video-format"
                value={videoFormat}
                onChange={(e) => {
                  const next = e.target.value as VideoFormat;
                  setVideoFormat(next);
                  setDurationSeconds(next === 'youtube_shorts_9_16' ? 60 : 300);
                }}
                className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3.5 py-2.5 text-sm text-[#f5f2eb] focus:outline-none focus:border-[#d4af37]/60"
              >
                <option value="youtube_shorts_9_16">YouTube Shorts (9:16)</option>
                <option value="youtube_long_16_9">YouTube Long Video (16:9)</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="topic-query" className="block text-xs font-medium text-slate-300 mb-1.5">
              Episode Subject & Research Focus
            </label>
            <textarea
              id="topic-query"
              required
              minLength={5}
              rows={3}
              value={topicQuery}
              onChange={(e) => setTopicQuery(e.target.value)}
              placeholder="Describe the specific episode, scripture focus, or moral question to research..."
              className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3.5 py-2.5 text-sm text-[#f5f2eb] placeholder-slate-500 focus:outline-none focus:border-[#d4af37]/60"
            />
          </div>

          <div>
            <label htmlFor="project-description" className="block text-xs font-medium text-slate-300 mb-1.5">
              Director Notes (Optional)
            </label>
            <input
              id="project-description"
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Visual tone, narrative pace, or target audience notes"
              className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3.5 py-2.5 text-sm text-[#f5f2eb] placeholder-slate-500 focus:outline-none focus:border-[#d4af37]/60"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-1">
            <div>
              <label htmlFor="primary-language" className="block text-xs font-medium text-slate-300 mb-1.5">
                Primary Screenplay Language
              </label>
              <select
                id="primary-language"
                value={primaryLanguage}
                onChange={(e) => handlePrimaryChange(e.target.value as SupportedLanguage)}
                className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3.5 py-2.5 text-sm text-[#f5f2eb] focus:outline-none focus:border-[#d4af37]/60"
              >
                {ALL_LANGUAGES.map((lang) => (
                  <option key={lang} value={lang}>
                    {LANGUAGE_LABELS[lang]}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <span className="block text-xs font-medium text-slate-300 mb-1.5">
                Target Localized Outputs
              </span>
              <div className="flex flex-wrap gap-2">
                {ALL_LANGUAGES.map((lang) => {
                  const selected = targetLanguages.includes(lang);
                  return (
                    <button
                      key={lang}
                      type="button"
                      onClick={() => toggleTargetLanguage(lang)}
                      className={`px-3 py-2 rounded-lg text-xs font-medium border transition-colors cursor-pointer ${
                        selected
                          ? 'bg-[#d4af37]/18 border-[#d4af37]/60 text-[#e7c868]'
                          : 'bg-[#070b15] border-slate-800 text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      {LANGUAGE_LABELS[lang]}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="duration-seconds" className="block text-xs font-medium text-slate-300 mb-1.5">
                Target Duration (Seconds)
              </label>
              <input
                id="duration-seconds"
                type="number"
                min={15}
                max={1800}
                value={durationSeconds}
                onChange={(e) => setDurationSeconds(Number(e.target.value))}
                className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3.5 py-2.5 text-sm text-[#f5f2eb] focus:outline-none focus:border-[#d4af37]/60"
              />
            </div>

            <div>
              <label htmlFor="cost-limit" className="block text-xs font-medium text-slate-300 mb-1.5">
                Generation Cost Guardrail (USD)
              </label>
              <input
                id="cost-limit"
                type="number"
                min={1}
                max={500}
                step="0.5"
                value={costLimitUsd}
                onChange={(e) => setCostLimitUsd(Number(e.target.value))}
                className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3.5 py-2.5 text-sm text-[#f5f2eb] focus:outline-none focus:border-[#d4af37]/60"
              />
            </div>
          </div>

          <div className="pt-4 border-t border-slate-800/80 flex items-center justify-end gap-3">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-lg text-sm text-slate-300 hover:text-white border border-slate-800 hover:bg-slate-900 cursor-pointer"
            >
              Cancel
            </button>
            <button
              id="submit-create-project-btn"
              type="submit"
              disabled={submitting}
              className="gold-action-btn px-5 py-2 rounded-lg text-sm cursor-pointer"
            >
              {submitting ? 'Saving Project...' : 'Create Project'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
