"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, ExternalLink, Printer, RefreshCw, ShieldCheck } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { useAuthStore } from "@/store/auth";

interface WorkspaceItem {
  id: string;
  title: string;
  mode: string;
  year: number;
}

interface CommitmentItem {
  text: string;
  finding_title: string;
  finding_id?: string | null;
}

interface GuardrailItem {
  metric: string;
  threshold: string;
  trigger_action: string;
}

interface YearPlanItem {
  id: string;
  commitments: {
    keep?: CommitmentItem[];
    stop?: CommitmentItem[];
    change?: CommitmentItem[];
  };
  guardrails: GuardrailItem[];
  first_decisive_move: {
    action?: string;
    grounded_in?: string;
    due_by?: string;
    committed?: boolean;
  };
  is_stale: boolean;
}

interface StoryItem {
  id: string;
  slug: string;
  audience: "PUBLIC" | "CLOSE_CIRCLE" | "TEAM";
  title: string;
  markdown_body: string;
  is_published: boolean;
  privacy_audit: {
    excluded_sources?: number;
    excluded_atoms?: number;
    redacted_terms_blocked?: number;
    leaks_detected?: number;
  };
  is_stale: boolean;
}

type ActiveTab = "plan" | "monograph";

export default function MonographPage() {
  const queryClient = useQueryClient();
  const { token, activeWorkspaceId } = useAuthStore();

  const [activeTab, setActiveTab] = useState<ActiveTab>("plan");
  const [audience, setAudience] = useState<"PUBLIC" | "CLOSE_CIRCLE" | "TEAM">("CLOSE_CIRCLE");
  const [copied, setCopied] = useState(false);
  const [statusNote, setStatusNote] = useState<string | null>(null);
  const [errorNote, setErrorNote] = useState<string | null>(null);

  const { data: workspaces } = useQuery<WorkspaceItem[]>({
    queryKey: ["workspaces"],
    queryFn: () => apiFetch<WorkspaceItem[]>("/api/v1/workspaces"),
    enabled: Boolean(token),
  });

  const activeWorkspace = useMemo(
    () => workspaces?.find((w) => w.id === activeWorkspaceId) ?? workspaces?.[0] ?? null,
    [workspaces, activeWorkspaceId]
  );

  const wsId = activeWorkspace?.id ?? activeWorkspaceId;

  const { data: plan, isLoading: planLoading } = useQuery<YearPlanItem | null>({
    queryKey: ["plan", wsId],
    queryFn: () => apiFetch<YearPlanItem | null>(`/api/v1/workspaces/${wsId}/outputs/plan`),
    enabled: Boolean(token && wsId),
  });

  const { data: story, isLoading: storyLoading } = useQuery<StoryItem | null>({
    queryKey: ["story", wsId],
    queryFn: () => apiFetch<StoryItem | null>(`/api/v1/workspaces/${wsId}/outputs/story`),
    enabled: Boolean(token && wsId),
  });

  const generatePlanMutation = useMutation({
    mutationFn: () =>
      apiFetch<YearPlanItem>(`/api/v1/workspaces/${wsId}/outputs/plan/generate`, {
        method: "POST",
      }),
    onSuccess: async () => {
      setErrorNote(null);
      setStatusNote("Year-Ahead Plan regenerated from current findings.");
      await queryClient.invalidateQueries({ queryKey: ["plan", wsId] });
    },
    onError: (err) => {
      setErrorNote(err instanceof ApiError ? err.message : "Plan generation failed.");
    },
  });

  const moveMutation = useMutation({
    mutationFn: (committed: boolean) =>
      apiFetch<YearPlanItem>(`/api/v1/workspaces/${wsId}/outputs/plan/move`, {
        method: "PATCH",
        body: JSON.stringify({ committed }),
      }),
    onSuccess: async (updated) => {
      setStatusNote(
        updated.first_decisive_move?.committed
          ? "First Decisive Move marked committed."
          : "First Decisive Move unmarked."
      );
      await queryClient.invalidateQueries({ queryKey: ["plan", wsId] });
    },
  });

  const generateStoryMutation = useMutation({
    mutationFn: (targetAudience: "PUBLIC" | "CLOSE_CIRCLE" | "TEAM") =>
      apiFetch<StoryItem>(`/api/v1/workspaces/${wsId}/outputs/story/generate`, {
        method: "POST",
        body: JSON.stringify({ audience: targetAudience }),
      }),
    onSuccess: async (created) => {
      setErrorNote(null);
      setStatusNote(
        `Story ready for ${created.audience.replace("_", " ")} · ${created.privacy_audit.excluded_atoms ?? 0} private entries hidden · ${created.privacy_audit.leaks_detected ?? 0} leaks.`
      );
      await queryClient.invalidateQueries({ queryKey: ["story", wsId] });
    },
    onError: (err) => {
      setErrorNote(err instanceof ApiError ? err.message : "Monograph generation failed.");
    },
  });

  const publishMutation = useMutation({
    mutationFn: (isPublished: boolean) =>
      apiFetch<StoryItem>(`/api/v1/workspaces/${wsId}/outputs/story/publish`, {
        method: "PATCH",
        body: JSON.stringify({ is_published: isPublished }),
      }),
    onSuccess: async (updated) => {
      setErrorNote(null);
      setStatusNote(
        updated.is_published
          ? `Published public link at /s/${updated.slug}`
          : "Unpublished public link."
      );
      await queryClient.invalidateQueries({ queryKey: ["story", wsId] });
    },
  });

  const handleCopyLink = async () => {
    if (!story) return;
    const url = `${window.location.origin}/s/${story.slug}`;
    await navigator.clipboard.writeText(url);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const primaryAction = () => {
    if (activeTab === "plan") {
      generatePlanMutation.mutate();
    } else {
      generateStoryMutation.mutate(audience);
    }
  };

  const isGenerating =
    activeTab === "plan" ? generatePlanMutation.isPending : generateStoryMutation.isPending;

  return (
    <div className="space-y-10">
      {/* Page opening */}
      <div className="no-print flex flex-col md:flex-row md:items-end justify-between gap-6 border-b border-line pb-8">
        <div className="space-y-3">
          <span className="app-kicker text-seal-light block">
            03 / PLAN &amp; STORY · NEXT YEAR&apos;S PLAN &amp; SHAREABLE SUMMARY · {activeWorkspace ? `${activeWorkspace.mode} ${activeWorkspace.year}` : "LOADING"}
          </span>
          <h1 className="app-display text-4xl md:text-5xl text-paper">
            Turn honest <span className="italic text-seal-light">insights</span> into next year.
          </h1>
          <p className="text-sm md:text-base text-muted max-w-2xl">
            Turn your insights into a realistic Keep / Stop / Change plan, set clear limits,
            and create a shareable year-in-review story that hides all private files.
          </p>
        </div>

        <button
          type="button"
          disabled={isGenerating || !wsId}
          onClick={primaryAction}
          className="seal-action shrink-0"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isGenerating ? "animate-spin" : ""}`} />
          <span>
            {isGenerating
              ? "Writing..."
              : activeTab === "plan"
              ? "Create Year Plan"
              : "Write Shareable Story"}
          </span>
        </button>
      </div>

      {statusNote && (
        <div className="no-print border-l-2 border-success bg-ink-raised px-4 py-3 flex items-center gap-2.5 text-xs font-mono text-paper">
          <Check className="w-4 h-4 text-success shrink-0" />
          <span>{statusNote}</span>
        </div>
      )}
      {errorNote && (
        <div role="alert" className="no-print border-l-2 border-danger bg-ink-raised px-4 py-3 text-xs font-mono text-danger">
          {errorNote}
        </div>
      )}

      {/* Two clean tabs */}
      <div className="no-print flex border-b border-line">
        <button
          type="button"
          onClick={() => setActiveTab("plan")}
          className={`px-6 py-3 app-kicker border-b-2 cursor-pointer transition-colors ${
            activeTab === "plan"
              ? "border-seal text-paper"
              : "border-transparent text-muted hover:text-paper"
          }`}
        >
          01 / NEXT YEAR&apos;S PLAN {plan?.is_stale ? "· NEEDS REFRESH" : ""}
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("monograph")}
          className={`px-6 py-3 app-kicker border-b-2 cursor-pointer transition-colors ${
            activeTab === "monograph"
              ? "border-seal text-paper"
              : "border-transparent text-muted hover:text-paper"
          }`}
        >
          02 / SHAREABLE STORY {story?.is_stale ? "· NEEDS REFRESH" : ""}
        </button>
      </div>

      {/* TAB 1: YEAR-AHEAD PLAN */}
      {activeTab === "plan" && (
        <div className="space-y-8">
          {plan?.is_stale && (
            <div className="border border-seal bg-ink-raised px-5 py-4 flex flex-wrap items-center justify-between gap-4">
              <div className="space-y-1">
                <span className="app-kicker text-seal-light block">NEEDS REFRESH · INSIGHTS CHANGED</span>
                <p className="text-sm text-muted">
                  Your insights or privacy locks changed since this plan was created. Click Refresh to update it.
                </p>
              </div>
              <button
                type="button"
                onClick={() => generatePlanMutation.mutate()}
                disabled={generatePlanMutation.isPending}
                className="ghost-action"
              >
                Refresh Plan →
              </button>
            </div>
          )}

          {planLoading ? (
            <div className="h-48 product-panel animate-pulse" />
          ) : !plan ? (
            <div className="product-panel p-10 text-center space-y-3">
              <p className="font-serif text-xl text-paper">No Year Plan created yet.</p>
              <p className="text-sm text-muted">
                First generate insights on the <Link href="/reckoning" className="text-seal-light underline">Insights</Link> tab, then click &ldquo;Create Year Plan&rdquo; above.
              </p>
            </div>
          ) : (
            <>
              {/* First Step */}
              <section className="product-panel border-l-4 border-l-seal p-6 md:p-8 flex flex-col md:flex-row md:items-center justify-between gap-6">
                <div className="space-y-2.5">
                  <span className="app-kicker text-seal-light block">
                    YOUR FIRST STEP
                  </span>
                  <p className="font-serif text-2xl md:text-3xl text-paper leading-snug">
                    {plan.first_decisive_move?.action}
                  </p>
                  <p className="font-mono text-xs text-muted">
                    Grounded in: {plan.first_decisive_move?.grounded_in ?? "Finding"} · Target:{" "}
                    {plan.first_decisive_move?.due_by ?? "Q1"}
                  </p>
                </div>

                <button
                  type="button"
                  disabled={moveMutation.isPending}
                  onClick={() =>
                    moveMutation.mutate(!Boolean(plan.first_decisive_move?.committed))
                  }
                  className={
                    plan.first_decisive_move?.committed
                      ? "ghost-action border-success text-success shrink-0"
                      : "seal-action shrink-0"
                  }
                >
                  {plan.first_decisive_move?.committed
                    ? "Committed ✓"
                    : "Mark Committed →"}
                </button>
              </section>

              {/* Keep / Stop / Change */}
              <section className="grid grid-cols-1 md:grid-cols-3 border border-line divide-y md:divide-y-0 md:divide-x divide-line bg-ink-raised">
                {(
                  [
                    { key: "keep", label: "KEEP", accent: "text-success" },
                    { key: "stop", label: "STOP", accent: "text-seal-light" },
                    { key: "change", label: "CHANGE", accent: "text-paper" },
                  ] as const
                ).map((col) => {
                  const items = plan.commitments?.[col.key] ?? [];
                  return (
                    <div key={col.key} className="p-6 space-y-5">
                      <span className={`app-kicker block ${col.accent}`}>
                        {col.label} ({items.length})
                      </span>
                      {items.length === 0 ? (
                        <p className="text-xs text-muted">No items listed.</p>
                      ) : (
                        <div className="space-y-4">
                          {items.map((item, idx) => (
                            <div key={idx} className="space-y-1.5 border-t border-line pt-3 first:border-t-0 first:pt-0">
                              <p className="text-sm text-paper leading-relaxed">{item.text}</p>
                              <span className="font-mono text-[11px] text-muted block">
                                Grounded in: {item.finding_title}
                                {item.finding_id ? ` (${item.finding_id.slice(0, 8)})` : ""}
                              </span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })}
              </section>

              {/* Capacity Guardrails */}
              <section className="product-panel">
                <div className="px-6 py-4 border-b border-line">
                  <span className="app-kicker text-paper">CAPACITY GUARDRAILS</span>
                </div>
                <div className="divide-y divide-line">
                  {(plan.guardrails ?? []).map((g, idx) => (
                    <div
                      key={idx}
                      className="px-6 py-4 grid grid-cols-1 md:grid-cols-12 gap-4 items-center"
                    >
                      <div className="md:col-span-3 font-mono text-xs text-paper uppercase">
                        {g.metric}
                      </div>
                      <div className="md:col-span-4 font-mono text-xs text-seal-light">
                        If {g.threshold}
                      </div>
                      <div className="md:col-span-5 text-sm text-muted">
                        → {g.trigger_action}
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            </>
          )}
        </div>
      )}

      {/* TAB 2: ANNUAL MONOGRAPH (VELLUM SURFACE) */}
      {activeTab === "monograph" && (
        <div className="space-y-6">
          {/* Controls bar */}
          <div className="no-print product-panel p-5 flex flex-wrap items-center justify-between gap-4">
            <div className="flex flex-wrap items-center gap-2">
              <span className="app-kicker text-muted mr-2">AUDIENCE:</span>
              {(["PUBLIC", "CLOSE_CIRCLE", "TEAM"] as const).map((aud) => (
                <button
                  key={aud}
                  type="button"
                  onClick={() => setAudience(aud)}
                  className={`px-3 py-1.5 app-kicker border cursor-pointer ${
                    audience === aud
                      ? "border-seal bg-seal text-[#fffaf0]"
                      : "border-line text-muted hover:text-paper"
                  }`}
                >
                  {aud.replace("_", " ")}
                </button>
              ))}
            </div>

            {story && (
              <div className="flex flex-wrap items-center gap-2.5">
                <button
                  type="button"
                  disabled={publishMutation.isPending}
                  onClick={() => publishMutation.mutate(!story.is_published)}
                  className={`ghost-action ${
                    story.is_published ? "border-success text-success" : ""
                  }`}
                >
                  {story.is_published ? "Published ✓" : "Publish Share Link"}
                </button>

                {story.is_published && (
                  <>
                    <button
                      type="button"
                      onClick={handleCopyLink}
                      className="ghost-action"
                    >
                      <Copy className="w-3.5 h-3.5" />
                      <span>{copied ? "Copied" : "Copy Link"}</span>
                    </button>
                    <Link
                      href={`/s/${story.slug}`}
                      target="_blank"
                      className="ghost-action"
                    >
                      <ExternalLink className="w-3.5 h-3.5" />
                      <span>Open /s/{story.slug}</span>
                    </Link>
                  </>
                )}

                <button
                  type="button"
                  onClick={() => window.print()}
                  className="ghost-action"
                >
                  <Printer className="w-3.5 h-3.5" />
                  <span>Print / PDF</span>
                </button>
              </div>
            )}
          </div>

          {story?.is_stale && (
            <div className="no-print border border-seal bg-ink-raised px-5 py-4 flex flex-wrap items-center justify-between gap-4">
              <div className="space-y-1">
                <span className="app-kicker text-seal-light block">NEEDS REFRESH · FILES OR INSIGHTS CHANGED</span>
                <p className="text-sm text-muted">
                  Refresh your story to reflect your latest insights and privacy settings.
                </p>
              </div>
              <button
                type="button"
                onClick={() => generateStoryMutation.mutate(audience)}
                disabled={generateStoryMutation.isPending}
                className="ghost-action"
              >
                Refresh Story →
              </button>
            </div>
          )}

          {storyLoading ? (
            <div className="h-96 paper-panel animate-pulse" />
          ) : !story ? (
            <div className="product-panel p-10 text-center space-y-3">
              <p className="font-serif text-xl text-paper">No Year-in-Review Story written yet.</p>
              <p className="text-sm text-muted">
                Pick who this story is for above and click &ldquo;Write Shareable Story&rdquo; to generate a privacy-checked summary.
              </p>
            </div>
          ) : (
            <article className="paper-panel p-8 sm:p-12 md:p-16 max-w-3xl mx-auto shadow-[18px_20px_0_rgba(207,77,60,0.68)]">
              {/* Narrow Story Header + Privacy Check Stamp */}
              <header className="border-b border-ink/15 pb-6 mb-8 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <span className="app-kicker text-seal-deep">
                    YEAR-IN-REVIEW STORY · {story.audience.replace("_", " ")}
                  </span>

                  <span className="app-kicker text-ink/75 inline-flex items-center gap-1.5 border border-ink/20 px-2.5 py-1">
                    <ShieldCheck className="w-3.5 h-3.5 text-seal-deep" />
                    <span>
                      {story.privacy_audit?.excluded_atoms ?? 0} PRIVATE HIDDEN ·{" "}
                      {story.privacy_audit?.redacted_terms_blocked ?? 0} WORDS BLOCKED ·{" "}
                      {story.privacy_audit?.leaks_detected ?? 0} LEAKS
                    </span>
                  </span>
                </div>

                <h2 className="app-display text-4xl md:text-5xl text-ink">
                  {story.title}
                </h2>
              </header>

              {/* Broad-margin Serif Essay */}
              <div className="space-y-6 font-serif text-lg md:text-[19px] leading-[1.75] text-ink/90">
                {story.markdown_body.split(/\n\s*\n/).map((para, i) => (
                  <p key={i}>{para.trim()}</p>
                ))}
              </div>

              <footer className="mt-12 pt-6 border-t border-ink/15 flex flex-wrap items-center justify-between gap-4">
                <span className="app-kicker text-ink/60">
                  REFLECTIONS · {activeWorkspace?.year ?? 2026} ARCHIVAL EDITION
                </span>
                <span className="app-kicker text-ink/60">
                  PRIVACY AUDIT PASSED · {story.privacy_audit?.leaks_detected ?? 0} LEAKS DETECTED
                </span>
              </footer>
            </article>
          )}
        </div>
      )}
    </div>
  );
}
