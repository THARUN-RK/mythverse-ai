import { useCallback, useEffect, useState, type FormEvent } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  Link2,
  Loader2,
  Send,
  ShieldCheck,
  Sparkles,
  Unlink,
} from 'lucide-react';
import { useSearchParams } from 'react-router-dom';
import { ApiError, resolveMediaUrl } from '../api/client';
import { fetchProjectRenders } from '../api/phase4';
import {
  approveVideo,
  connectYouTube,
  disconnectYouTube,
  fetchProjectPublishing,
  fetchYouTubeStatus,
  runVideoQA,
  uploadToYouTube,
} from '../api/phase5';
import { fetchProjects } from '../api/projects';
import { AppShell } from '../components/layout/AppShell';
import type {
  GeneratedVideoItem,
  Project,
  PublishingJobItem,
  QAReportResponse,
  YouTubeConnectionStatus,
} from '../types';

export function PublishingStudioPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState('');
  const [videos, setVideos] = useState<GeneratedVideoItem[]>([]);
  const [selectedVideoId, setSelectedVideoId] = useState('');
  const [ytConnection, setYtConnection] = useState<YouTubeConnectionStatus | null>(null);
  const [jobs, setJobs] = useState<PublishingJobItem[]>([]);
  const [qaReport, setQaReport] = useState<QAReportResponse | null>(null);

  const [includeAiAudit, setIncludeAiAudit] = useState(false);
  const [reviewerNotes, setReviewerNotes] = useState('');
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [tagsInput, setTagsInput] = useState('IndianMythology, Dharma, MythverseAI');
  const [privacyStatus, setPrivacyStatus] = useState<'private' | 'unlisted' | 'public'>('private');

  const [loading, setLoading] = useState(true);
  const [connecting, setConnecting] = useState(false);
  const [runningQa, setRunningQa] = useState(false);
  const [approving, setApproving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(() => {
    const ytErr = searchParams.get('youtube_error');
    return ytErr ? `YouTube authorization notice: ${ytErr}` : null;
  });
  const [notice, setNotice] = useState<string | null>(() => {
    const connectedFlag = searchParams.get('youtube_connected');
    const channel = searchParams.get('channel');
    return connectedFlag === 'true'
      ? `YouTube channel connected: ${channel || 'Verified Channel'}`
      : null;
  });

  useEffect(() => {
    if (searchParams.has('youtube_connected') || searchParams.has('youtube_error')) {
      setSearchParams({}, { replace: true });
    }
  }, [searchParams, setSearchParams]);

  const reloadProjectWorkspace = useCallback(async (projectId: string) => {
    if (!projectId) return;
    const [rendersRes, pubRes] = await Promise.all([
      fetchProjectRenders(projectId),
      fetchProjectPublishing(projectId),
    ]);
    const finalOnly = rendersRes.videos.filter((v) => v.video_type === 'final_render');
    const allRenders = finalOnly.length > 0 ? finalOnly : rendersRes.videos;
    setVideos(allRenders);
    setSelectedVideoId((prev) =>
      prev && allRenders.some((v) => v.id === prev) ? prev : allRenders[0]?.id ?? ''
    );
    setYtConnection(pubRes.youtube_connection);
    setJobs(pubRes.jobs);
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchProjects(),
      fetchYouTubeStatus().catch(() => null),
    ])
      .then(([res, ytStatus]) => {
        if (!active) return;
        setProjects(res.projects);
        if (ytStatus) {
          setYtConnection(ytStatus);
        }
        if (res.projects.length > 0) {
          const first = res.projects[0];
          setSelectedProjectId(first.id);
          setTitle(first.title);
          setDescription(first.description || first.topic_query);
        }
      })
      .catch((err) => {
        if (active && err instanceof ApiError) {
          setError(err.detail);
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
    Promise.all([
      fetchProjectRenders(selectedProjectId),
      fetchProjectPublishing(selectedProjectId),
    ])
      .then(([rendersRes, pubRes]) => {
        if (!active) return;
        const finalOnly = rendersRes.videos.filter((v) => v.video_type === 'final_render');
        const allRenders = finalOnly.length > 0 ? finalOnly : rendersRes.videos;
        setVideos(allRenders);
        setSelectedVideoId((prev) =>
          prev && allRenders.some((v) => v.id === prev) ? prev : allRenders[0]?.id ?? ''
        );
        setYtConnection(pubRes.youtube_connection);
        setJobs(pubRes.jobs);
      })
      .catch(() => null);
    return () => {
      active = false;
    };
  }, [selectedProjectId]);

  const handleProjectChange = (projectId: string) => {
    setSelectedProjectId(projectId);
    setQaReport(null);
    const proj = projects.find((p) => p.id === projectId);
    if (proj) {
      setTitle(proj.title);
      setDescription(proj.description || proj.topic_query);
    }
  };

  const selectedVideo = videos.find((v) => v.id === selectedVideoId) ?? null;

  const handleConnectYouTube = async () => {
    setError(null);
    setNotice(null);
    setConnecting(true);
    try {
      const res = await connectYouTube({});
      if (res.action === 'authorize_redirect' && res.authorization_url) {
        window.location.href = res.authorization_url;
        return;
      }
      setYtConnection(res.connection);
      setNotice(`Connected to ${res.connection.channel_title ?? 'YouTube'}.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Unable to connect YouTube OAuth2.');
    } finally {
      setConnecting(false);
    }
  };

  const handleDisconnectYouTube = async () => {
    setError(null);
    setNotice(null);
    try {
      const res = await disconnectYouTube();
      setYtConnection(res);
      setNotice('YouTube channel disconnected cleanly.');
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Disconnect failed.');
    }
  };

  const handleRunQa = async () => {
    if (!selectedProjectId || !selectedVideoId) return;
    setError(null);
    setNotice(null);
    setRunningQa(true);
    try {
      const report = await runVideoQA(selectedProjectId, selectedVideoId, includeAiAudit);
      setQaReport(report);
      setNotice(`Quality Agent completed: ${report.qa_status.toUpperCase()}.`);
      await reloadProjectWorkspace(selectedProjectId);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Quality check failed.');
    } finally {
      setRunningQa(false);
    }
  };

  const handleApproval = async (approved: boolean) => {
    if (!selectedProjectId || !selectedVideoId) return;
    setError(null);
    setNotice(null);
    setApproving(true);
    try {
      await approveVideo(selectedProjectId, selectedVideoId, {
        approved,
        reviewer_notes: reviewerNotes.trim() || undefined,
      });
      setNotice(approved ? 'Video approved for YouTube publishing.' : 'Video returned to editing.');
      await reloadProjectWorkspace(selectedProjectId);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Approval update failed.');
    } finally {
      setApproving(false);
    }
  };

  const handleUpload = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedProjectId || !selectedVideoId) return;
    setError(null);
    setNotice(null);
    setUploading(true);
    try {
      const parsedTags = tagsInput
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean);
      const job = await uploadToYouTube({
        project_id: selectedProjectId,
        video_id: selectedVideoId,
        title: title.trim(),
        description: description.trim(),
        tags: parsedTags,
        privacy_status: privacyStatus,
      });
      setNotice(`Published to YouTube (${job.external_video_id ?? job.status}).`);
      await reloadProjectWorkspace(selectedProjectId);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'YouTube upload failed.');
    } finally {
      setUploading(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-8">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#e7c868]">
              Quality Gate & YouTube OAuth2
            </p>
            <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#f5f2eb] mt-1">
              Publishing Studio
            </h1>
            <p className="text-sm text-slate-400 mt-1">
              Audit rendered videos with the Quality Agent, complete manual preview approval, and publish securely to YouTube.
            </p>
          </div>

          {projects.length > 0 && (
            <select
              value={selectedProjectId}
              onChange={(e) => handleProjectChange(e.target.value)}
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
        {notice && (
          <div className="rounded-xl bg-emerald-950/40 border border-emerald-500/35 p-4 text-xs text-emerald-200">
            {notice}
          </div>
        )}

        {loading ? (
          <div className="surface-panel rounded-xl p-8 text-center text-sm text-slate-400">
            Loading Publishing Studio...
          </div>
        ) : (
          <div className="space-y-6">
            {/* Step 0: YouTube OAuth Channel Banner */}
            <section className="surface-panel rounded-2xl p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2 text-xs uppercase tracking-wider font-mono-code text-[#e7c868]">
                  <Link2 className="h-3.5 w-3.5" />
                  YouTube Channel Connection
                </div>
                {ytConnection?.connected ? (
                  <p className="text-sm text-[#f5f2eb]">
                    Connected to <strong>{ytConnection.channel_title}</strong>
                    {ytConnection.channel_handle ? ` (${ytConnection.channel_handle})` : ''}
                  </p>
                ) : (
                  <p className="text-xs text-slate-400">
                    {ytConnection?.youtube_oauth_configured
                      ? 'OAuth client ready. Connect your Google/YouTube channel to enable uploads.'
                      : 'Configure YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET on the backend to enable live YouTube OAuth.'}
                  </p>
                )}
              </div>

              <div className="flex items-center gap-2">
                {ytConnection?.connected ? (
                  <button
                    type="button"
                    onClick={handleDisconnectYouTube}
                    className="rounded-lg border border-rose-500/40 bg-rose-950/30 px-4 py-2 text-xs text-rose-200 hover:bg-rose-950/50 inline-flex items-center gap-2 cursor-pointer"
                  >
                    <Unlink className="h-3.5 w-3.5" />
                    Disconnect Channel
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={handleConnectYouTube}
                    disabled={connecting}
                    className="gold-action-btn px-4 py-2 rounded-lg text-xs inline-flex items-center gap-2 cursor-pointer"
                  >
                    {connecting ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Link2 className="h-3.5 w-3.5" />
                    )}
                    Connect YouTube Channel
                  </button>
                )}
              </div>
            </section>

            {/* Step 13 & 14: QA + Preview + Approval & Step 15 Upload */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              <section className="lg:col-span-7 surface-panel-gold rounded-2xl p-6 space-y-5">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-[#e7c868]">
                    <ShieldCheck className="h-4 w-4" />
                    <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                      Step 13–14: Quality Agent & Preview Gate
                    </h2>
                  </div>

                  {selectedVideo && (
                    <span className="text-[11px] font-mono-code px-2 py-0.5 rounded bg-[#070b15] border border-slate-800 text-slate-300">
                      QA: {selectedVideo.qa_status.toUpperCase()} · {selectedVideo.user_approved ? 'APPROVED' : 'UNAPPROVED'}
                    </span>
                  )}
                </div>

                {videos.length === 0 ? (
                  <p className="text-xs text-slate-400 py-8 text-center">
                    No rendered videos exist yet for this project. Assemble a final render in Video Editor first.
                  </p>
                ) : (
                  <div className="space-y-4">
                    <div>
                      <label className="block text-xs text-slate-300 mb-1">Select Rendered Video</label>
                      <select
                        value={selectedVideoId}
                        onChange={(e) => {
                          setSelectedVideoId(e.target.value);
                          setQaReport(null);
                        }}
                        className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                      >
                        {videos.map((v) => (
                          <option key={v.id} value={v.id}>
                            {v.video_type} · {v.language.toUpperCase()} · {v.resolution ?? 'unknown'} · {v.qa_status}
                          </option>
                        ))}
                      </select>
                    </div>

                    {selectedVideo?.signed_video_url ? (
                      <video
                        controls
                        className="w-full rounded-lg border border-slate-800 max-h-72 bg-black"
                        src={resolveMediaUrl(selectedVideo.signed_video_url)}
                      />
                    ) : (
                      selectedVideo && (
                        <div className="rounded-lg bg-[#070b15] border border-slate-800 p-3 text-[11px] font-mono-code text-slate-400 truncate">
                          Source URI: {selectedVideo.gcs_uri}
                        </div>
                      )
                    )}

                    <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                      <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={includeAiAudit}
                          onChange={(e) => setIncludeAiAudit(e.target.checked)}
                          className="accent-[#d4af37]"
                        />
                        Include Gemini AI scriptural & YouTube policy audit
                      </label>

                      <button
                        type="button"
                        onClick={handleRunQa}
                        disabled={runningQa}
                        className="rounded-lg border border-[#d4af37]/50 bg-[#d4af37]/10 px-3.5 py-2 text-xs text-[#f3df96] hover:bg-[#d4af37]/20 inline-flex items-center gap-2 cursor-pointer"
                      >
                        {runningQa ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                        Run Quality Agent
                      </button>
                    </div>

                    {qaReport && qaReport.video_id === selectedVideoId && (
                      <div className="rounded-xl bg-[#070b15] border border-slate-800 p-4 space-y-2.5">
                        <div className="text-xs font-semibold text-[#e7c868]">
                          QA Checklist ({qaReport.checks.filter((c) => c.passed).length}/{qaReport.checks.length} Passed)
                        </div>
                        <div className="space-y-1.5">
                          {qaReport.checks.map((item) => (
                            <div key={item.check_name} className="flex items-start gap-2 text-xs">
                              {item.passed ? (
                                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 shrink-0 mt-0.5" />
                              ) : (
                                <AlertTriangle className="h-3.5 w-3.5 text-amber-400 shrink-0 mt-0.5" />
                              )}
                              <div>
                                <span className="font-mono-code text-slate-200">{item.check_name}</span>
                                <span className="text-slate-400 block">{item.detail}</span>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    <div className="border-t border-slate-800/80 pt-4 space-y-3">
                      <input
                        type="text"
                        placeholder="Reviewer notes (optional)..."
                        value={reviewerNotes}
                        onChange={(e) => setReviewerNotes(e.target.value)}
                        className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                      />
                      <div className="grid grid-cols-2 gap-3">
                        <button
                          type="button"
                          onClick={() => handleApproval(true)}
                          disabled={approving}
                          className="gold-action-btn py-2 rounded-lg text-xs inline-flex items-center justify-center gap-2 cursor-pointer"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Approve for Publishing
                        </button>
                        <button
                          type="button"
                          onClick={() => handleApproval(false)}
                          disabled={approving}
                          className="rounded-lg border border-slate-700 bg-[#070b15] py-2 text-xs text-slate-300 hover:border-rose-500/50 hover:text-rose-200 cursor-pointer"
                        >
                          Return to Editor
                        </button>
                      </div>
                    </div>
                  </div>
                )}
              </section>

              <form onSubmit={handleUpload} className="lg:col-span-5 surface-panel rounded-2xl p-6 space-y-4 h-fit">
                <div className="flex items-center gap-2 text-[#e7c868]">
                  <Send className="h-4 w-4" />
                  <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                    Step 15: Upload to YouTube
                  </h2>
                </div>

                <div>
                  <label className="block text-xs text-slate-300 mb-1">Video Title</label>
                  <input
                    required
                    minLength={3}
                    maxLength={100}
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                  />
                </div>

                <div>
                  <label className="block text-xs text-slate-300 mb-1">Description & Citations</label>
                  <textarea
                    required
                    rows={4}
                    minLength={5}
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                  />
                </div>

                <div>
                  <label className="block text-xs text-slate-300 mb-1">Tags (comma-separated)</label>
                  <input
                    value={tagsInput}
                    onChange={(e) => setTagsInput(e.target.value)}
                    className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                  />
                </div>

                <div>
                  <label className="block text-xs text-slate-300 mb-1">Visibility</label>
                  <select
                    value={privacyStatus}
                    onChange={(e) =>
                      setPrivacyStatus(e.target.value as 'private' | 'unlisted' | 'public')
                    }
                    className="w-full rounded-lg bg-[#070b15] border border-slate-800 px-3 py-2 text-xs text-[#f5f2eb]"
                  >
                    <option value="private">Private (Recommended First)</option>
                    <option value="unlisted">Unlisted</option>
                    <option value="public">Public</option>
                  </select>
                </div>

                <button
                  type="submit"
                  disabled={uploading || !selectedVideo?.user_approved || !ytConnection?.connected}
                  className="gold-action-btn w-full py-2.5 rounded-lg text-xs inline-flex items-center justify-center gap-2 cursor-pointer"
                >
                  {uploading ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      Uploading to YouTube...
                    </>
                  ) : (
                    <>
                      <Send className="h-3.5 w-3.5" />
                      Publish Approved Video
                    </>
                  )}
                </button>
                {!selectedVideo?.user_approved && (
                  <p className="text-[11px] text-amber-300/90">
                    Approve a rendered video in Step 14 to unlock publishing.
                  </p>
                )}
              </form>
            </div>

            {/* Publishing History */}
            <section className="surface-panel rounded-2xl p-6 space-y-4">
              <h2 className="font-display text-base font-semibold text-[#f5f2eb]">
                Publishing History ({jobs.length})
              </h2>
              {jobs.length === 0 ? (
                <p className="text-xs text-slate-400">No YouTube uploads executed for this project yet.</p>
              ) : (
                <div className="space-y-2.5">
                  {jobs.map((job) => (
                    <div
                      key={job.id}
                      className="rounded-xl bg-[#070b15] border border-slate-800 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs"
                    >
                      <div className="space-y-1">
                        <div className="font-medium text-[#f5f2eb]">{job.title}</div>
                        <div className="font-mono-code text-[11px] text-slate-400">
                          {job.platform.toUpperCase()} · {job.language.toUpperCase()} · {job.privacy_status} · Status: {job.status}
                        </div>
                        {job.error_message && (
                          <div className="text-[11px] text-rose-300">{job.error_message}</div>
                        )}
                      </div>
                      <div className="flex items-center gap-4 text-[11px] font-mono-code text-slate-300">
                        <span>{job.analytics_views} views</span>
                        <span>{job.analytics_likes} likes</span>
                        {job.external_url && (
                          <a
                            href={job.external_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 text-[#e7c868] hover:underline"
                          >
                            Watch <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
        )}
      </div>
    </AppShell>
  );
}
