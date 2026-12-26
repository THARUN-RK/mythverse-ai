import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { ImagePlus, Plus, Users } from 'lucide-react';
import { ApiError, resolveMediaUrl } from '../api/client';
import { fetchProjects } from '../api/projects';
import {
  createCharacter,
  fetchProjectCharacters,
  generateCharacterReferenceImage,
} from '../api/stories';
import { AppShell } from '../components/layout/AppShell';
import type { CharacterItem, Project } from '../types';

export function CharacterLibraryPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState('');
  const [characters, setCharacters] = useState<CharacterItem[]>([]);
  const [loading, setLoading] = useState(true);

  const [name, setName] = useState('');
  const [roleInStory, setRoleInStory] = useState('');
  const [canonicalDesc, setCanonicalDesc] = useState('');
  const [visualPrompt, setVisualPrompt] = useState('');
  const [attire, setAttire] = useState('');
  const [voiceProfile, setVoiceProfile] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [imageBusyId, setImageBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reloadChars = useCallback(async (projectId: string) => {
    if (!projectId) return;
    const res = await fetchProjectCharacters(projectId);
    setCharacters(res.characters);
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
    fetchProjectCharacters(selectedProjectId)
      .then((res) => {
        if (active) setCharacters(res.characters);
      })
      .catch(() => null);
    return () => {
      active = false;
    };
  }, [selectedProjectId]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedProjectId) return;
    setError(null);
    setSubmitting(true);
    try {
      await createCharacter({
        project_id: selectedProjectId,
        name,
        role_in_story: roleInStory.trim() || undefined,
        canonical_description: canonicalDesc,
        visual_style_prompt: visualPrompt,
        attire_and_iconography: attire.trim() || undefined,
        voice_profile: voiceProfile.trim() || undefined,
      });
      setName('');
      setRoleInStory('');
      setCanonicalDesc('');
      setVisualPrompt('');
      setAttire('');
      setVoiceProfile('');
      await reloadChars(selectedProjectId);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Unable to save character.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleGeneratePortrait = async (characterId: string) => {
    setError(null);
    setImageBusyId(characterId);
    try {
      await generateCharacterReferenceImage(characterId);
      if (selectedProjectId) await reloadChars(selectedProjectId);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Portrait generation unavailable.');
    } finally {
      setImageBusyId(null);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#e7c868]">
              Consistent Iconography & Visual Bible
            </p>
            <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#f5f2eb] mt-1">
              Character Library
            </h1>
            <p className="text-sm text-slate-400 mt-1">
              Maintain canonical attire, iconography, voice profiles, and portrait visual references across every scene.
            </p>
          </div>

          {projects.length > 0 && (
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
          )}
        </div>

        {error && (
          <div role="alert" className="rounded-xl bg-rose-950/45 border border-rose-500/40 p-4 text-xs text-rose-200">
            {error}
          </div>
        )}

        {loading ? (
          <div className="surface-panel rounded-xl p-8 text-center text-sm text-slate-400">
            Loading characters...
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
            <form onSubmit={handleCreate} className="lg:col-span-2 surface-panel-gold rounded-2xl p-6 space-y-3 h-fit">
              <div className="flex items-center gap-2 text-[#e7c868] pb-1">
                <Users className="h-4 w-4" />
                <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                  Add Character Bible Entry
                </h2>
              </div>

              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Character Name (e.g., Arjuna)"
                className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-sm text-[#f5f2eb]"
              />
              <input
                type="text"
                value={roleInStory}
                onChange={(e) => setRoleInStory(e.target.value)}
                placeholder="Role in Story (e.g., Pandava Archer)"
                className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
              />
              <textarea
                required
                rows={2}
                value={canonicalDesc}
                onChange={(e) => setCanonicalDesc(e.target.value)}
                placeholder="Canonical textual description..."
                className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
              />
              <textarea
                required
                rows={2}
                value={visualPrompt}
                onChange={(e) => setVisualPrompt(e.target.value)}
                placeholder="Visual style prompt for consistent Veo / image generation..."
                className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
              />
              <input
                type="text"
                value={attire}
                onChange={(e) => setAttire(e.target.value)}
                placeholder="Attire & iconography (e.g., Gandiva bow, golden crown)"
                className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
              />
              <input
                type="text"
                value={voiceProfile}
                onChange={(e) => setVoiceProfile(e.target.value)}
                placeholder="Narration voice profile"
                className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
              />
              <button
                type="submit"
                disabled={submitting || !selectedProjectId}
                className="gold-action-btn w-full py-2.5 rounded-lg text-xs inline-flex items-center justify-center gap-1.5 cursor-pointer"
              >
                <Plus className="h-3.5 w-3.5" />
                {submitting ? 'Saving...' : 'Save Character'}
              </button>
            </form>

            <div className="lg:col-span-3 space-y-4">
              {characters.length === 0 ? (
                <div className="surface-panel rounded-2xl p-8 text-center text-xs text-slate-400">
                  No characters created yet. Extract automatically in Scene Manager or add one on the left.
                </div>
              ) : (
                characters.map((ch) => (
                  <div key={ch.id} className="surface-panel rounded-2xl p-5 space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <h3 className="text-base font-semibold text-[#f5f2eb]">{ch.name}</h3>
                        {ch.role_in_story && (
                          <p className="text-xs text-[#e7c868]">{ch.role_in_story}</p>
                        )}
                      </div>
                      <button
                        type="button"
                        disabled={imageBusyId === ch.id}
                        onClick={() => handleGeneratePortrait(ch.id)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs border border-[#d4af37]/40 text-[#e7c868] hover:bg-[#d4af37]/10 cursor-pointer"
                      >
                        <ImagePlus className="h-3.5 w-3.5" />
                        {imageBusyId === ch.id ? 'Generating...' : 'Portrait Reference'}
                      </button>
                    </div>

                    <p className="text-xs text-slate-300 leading-relaxed">{ch.canonical_description}</p>
                    <p className="text-[11px] font-mono-code text-slate-400 bg-[#070b15] rounded-lg p-2.5 border border-slate-800">
                      Prompt: {ch.visual_style_prompt}
                    </p>

                    {ch.attire_and_iconography && (
                      <p className="text-xs text-slate-400">
                        <strong className="text-slate-300">Iconography:</strong> {ch.attire_and_iconography}
                      </p>
                    )}

                    {ch.references.length > 0 && (
                      <div className="flex flex-wrap gap-3 pt-1">
                        {ch.references.map((ref) =>
                          ref.signed_url ? (
                            <img
                              key={ref.id}
                              src={resolveMediaUrl(ref.signed_url)}
                              alt={ch.name}
                              className="h-24 w-36 object-cover rounded-lg border border-slate-800"
                            />
                          ) : (
                            <span
                              key={ref.id}
                              className="text-[11px] font-mono-code text-slate-400 px-2.5 py-1 rounded bg-[#070b15] border border-slate-800"
                            >
                              {ref.gcs_uri}
                            </span>
                          )
                        )}
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
