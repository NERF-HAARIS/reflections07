"use client";

import Link from "next/link";
import { FormEvent, useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import { Check, Lock, LockOpen, MessageSquare, Sparkles } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { useAuthStore } from "@/store/auth";

interface WorkspaceItem {
  id: string;
  title: string;
  mode: string;
  year: number;
  status: string;
}

interface RevisionItem {
  id: string;
  version: number;
  user_challenge: string;
  assistant_response: string;
  previous_thesis: string;
  new_thesis: string;
  outcome: "REVISED" | "HELD_GROUND" | "DISMISSED";
  created_at: string;
}

interface FindingItem {
  id: string;
  kind: "PATTERN" | "TURNING_POINT" | "BLIND_SPOT";
  title: string;
  thesis: string;
  evidence_strength: "STRONG" | "MODERATE" | "THIN";
  epistemic_caveat: string;
  cited_atom_ids: string[];
  status: "PROPOSED" | "ACCEPTED" | "CHALLENGED" | "REVISED" | "DISMISSED";
  version: number;
  contains_private_evidence: boolean;
  revisions: RevisionItem[];
}

interface QAMessageItem {
  id: string;
  role: "USER" | "ASSISTANT";
  content: string;
  citations: string[];
  evidence_strength: string | null;
  epistemic_caveat: string | null;
  created_at: string;
}

interface EvidenceDetail {
  id: string;
  ref_code: string;
  source_id: string;
  source_filename: string;
  source_type: string;
  modality: string;
  occurred_at: string | null;
  month_key: string;
  content: string;
  numeric_value: number | null;
  category: string | null;
  is_private: boolean;
}

type FilterKind = "ALL" | "PATTERN" | "TURNING_POINT" | "BLIND_SPOT";

const EXAMPLE_QUESTIONS = [
  "Which months drained me most, and why?",
  "Where did my calendar contradict my stated goals?",
  "What happened in months with thin or missing records?",
];

export default function ReckoningPage() {
  const queryClient = useQueryClient();
  const { token, activeWorkspaceId } = useAuthStore();

  const [filterKind, setFilterKind] = useState<FilterKind>("ALL");
  const [openChallengeId, setOpenChallengeId] = useState<string | null>(null);
  const [challengeInputs, setChallengeInputs] = useState<Record<string, string>>({});
  const [selectedRefCode, setSelectedRefCode] = useState<string | null>(null);
  const [questionInput, setQuestionInput] = useState("");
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

  const { data: findings = [], isLoading: findingsLoading } = useQuery<FindingItem[]>({
    queryKey: ["findings", wsId],
    queryFn: () => apiFetch<FindingItem[]>(`/api/v1/workspaces/${wsId}/findings`),
    enabled: Boolean(token && wsId),
  });

  const { data: qaMessages = [], isLoading: qaLoading } = useQuery<QAMessageItem[]>({
    queryKey: ["qa", wsId],
    queryFn: () => apiFetch<QAMessageItem[]>(`/api/v1/workspaces/${wsId}/qa`),
    enabled: Boolean(token && wsId),
  });

  // Select first cited atom automatically so Evidence Inspector is populated on arrival
  useEffect(() => {
    if (!selectedRefCode && findings.length > 0) {
      const firstRef = findings.find((f) => f.cited_atom_ids.length > 0)?.cited_atom_ids[0];
      if (firstRef) setSelectedRefCode(firstRef);
    }
  }, [findings, selectedRefCode]);

  const { data: inspectedEvidence, isFetching: evidenceLoading } = useQuery<EvidenceDetail>({
    queryKey: ["evidence", wsId, selectedRefCode],
    queryFn: () =>
      apiFetch<EvidenceDetail>(
        `/api/v1/workspaces/${wsId}/sources/evidence/${encodeURIComponent(selectedRefCode!)}`
      ),
    enabled: Boolean(token && wsId && selectedRefCode),
  });

  const runReckoningMutation = useMutation({
    mutationFn: () =>
      apiFetch<FindingItem[]>(`/api/v1/workspaces/${wsId}/findings/run`, {
        method: "POST",
      }),
    onSuccess: async (created) => {
      setErrorNote(null);
      setStatusNote(`Analysis complete · ${created.length} insights backed by your entries.`);
      setOpenChallengeId(null);
      await queryClient.invalidateQueries({ queryKey: ["findings", wsId] });
    },
    onError: (err) => {
      setStatusNote(null);
      setErrorNote(err instanceof ApiError ? err.message : "Could not generate insights.");
    },
  });

  const statusMutation = useMutation({
    mutationFn: ({ findingId, status }: { findingId: string; status: "ACCEPTED" | "DISMISSED" | "PROPOSED" }) =>
      apiFetch<FindingItem>(`/api/v1/workspaces/${wsId}/findings/${findingId}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["findings", wsId] });
    },
  });

  const challengeMutation = useMutation({
    mutationFn: ({ findingId, userChallenge }: { findingId: string; userChallenge: string }) =>
      apiFetch<{ finding: FindingItem; revision: RevisionItem }>(
        `/api/v1/workspaces/${wsId}/findings/${findingId}/challenge`,
        {
          method: "POST",
          body: JSON.stringify({ user_challenge: userChallenge }),
        }
      ),
    onSuccess: async (res, vars) => {
      setErrorNote(null);
      setChallengeInputs((prev) => ({ ...prev, [vars.findingId]: "" }));
      setStatusNote(
        res.revision.outcome === "REVISED"
          ? `Insight updated to v${res.finding.version}. Your Year Plan & Story now need a quick refresh.`
          : "Your uploaded records strongly contradict that point, so the insight stayed as-is."
      );
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["findings", wsId] }),
        queryClient.invalidateQueries({ queryKey: ["plan", wsId] }),
        queryClient.invalidateQueries({ queryKey: ["story", wsId] }),
      ]);
    },
    onError: (err) => {
      setErrorNote(err instanceof ApiError ? err.message : "Challenge submission failed.");
    },
  });

  const askMutation = useMutation({
    mutationFn: (question: string) =>
      apiFetch<{ user_message: QAMessageItem; assistant_message: QAMessageItem }>(
        `/api/v1/workspaces/${wsId}/qa/ask`,
        {
          method: "POST",
          body: JSON.stringify({ question }),
        }
      ),
    onSuccess: async (res) => {
      setErrorNote(null);
      setQuestionInput("");
      if (res.assistant_message.citations.length > 0) {
        setSelectedRefCode(res.assistant_message.citations[0]);
      }
      await queryClient.invalidateQueries({ queryKey: ["qa", wsId] });
    },
    onError: (err) => {
      setErrorNote(err instanceof ApiError ? err.message : "Unable to interrogate record.");
    },
  });

  const toggleSourcePrivacyMutation = useMutation({
    mutationFn: ({ sourceId, isPrivate }: { sourceId: string; isPrivate: boolean }) =>
      apiFetch(`/api/v1/workspaces/${wsId}/sources/${sourceId}/privacy`, {
        method: "PATCH",
        body: JSON.stringify({ is_private: isPrivate }),
      }),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["evidence", wsId, selectedRefCode] }),
        queryClient.invalidateQueries({ queryKey: ["findings", wsId] }),
        queryClient.invalidateQueries({ queryKey: ["sources", wsId] }),
      ]);
    },
  });

  const filteredFindings = useMemo(() => {
    if (filterKind === "ALL") return findings;
    return findings.filter((f) => f.kind === filterKind);
  }, [findings, filterKind]);

  const handleAskSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!questionInput.trim()) return;
    askMutation.mutate(questionInput.trim());
  };

  const { acceptedCount, revisedCount } = useMemo(() => {
    let accepted = 0;
    let revised = 0;
    for (const f of findings) {
      if (f.status === "ACCEPTED") accepted += 1;
      if (f.status === "REVISED") revised += 1;
    }
    return { acceptedCount: accepted, revisedCount: revised };
  }, [findings]);

  return (
    <div className="space-y-10">
      {/* Page opening */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-6 border-b border-line pb-8">
        <div className="space-y-3">
          <span className="app-kicker text-seal-light block">
            02 / YOUR YEAR INSIGHTS · PATTERNS, TURNING POINTS &amp; BLIND SPOTS · {activeWorkspace ? `${activeWorkspace.mode} ${activeWorkspace.year}` : "LOADING"}
          </span>
          <h1 className="app-display text-4xl md:text-5xl text-paper">
            Where memory and <span className="italic text-seal-light">record</span> meet.
          </h1>
          <p className="text-sm md:text-base text-muted max-w-2xl">
            See patterns, turning points, and quiet blind spots from your files. Click any [EV-XXX] tag to read the original note or event, push back if something feels off, or ask a question below.
          </p>
          <p className="app-kicker text-muted pt-1">
            {findings.length} INSIGHTS · {acceptedCount} ACCEPTED · {revisedCount} UPDATED
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3 shrink-0">
          <button
            type="button"
            disabled={runReckoningMutation.isPending || !wsId}
            onClick={() => runReckoningMutation.mutate()}
            className="seal-action"
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span>
              {runReckoningMutation.isPending ? "Analysing..." : "Generate Insights"}
            </span>
          </button>
          <Link href="/monograph" className="ghost-action">
            Plan &amp; Story →
          </Link>
        </div>
      </div>

      {statusNote && (
        <div className="border-l-2 border-success bg-ink-raised px-4 py-3 flex items-center gap-2.5 text-xs font-mono text-paper">
          <Check className="w-4 h-4 text-success shrink-0" />
          <span>{statusNote}</span>
        </div>
      )}
      {errorNote && (
        <div role="alert" className="border-l-2 border-danger bg-ink-raised px-4 py-3 text-xs font-mono text-danger">
          {errorNote}
        </div>
      )}

      {/* Main Asymmetric Desk: Findings + Q&A on left, Fixed Evidence Inspector on right */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        <div className="lg:col-span-8 space-y-10">
          {/* Findings Register */}
          <section className="product-panel">
            <div className="px-6 py-4 border-b border-line flex flex-wrap items-center justify-between gap-4">
              <span className="app-kicker text-paper">
                KEY INSIGHTS ({filteredFindings.length})
              </span>

              <div className="flex flex-wrap items-center gap-1.5">
                {(
                  [
                    { key: "ALL", label: "ALL" },
                    { key: "PATTERN", label: "PATTERNS" },
                    { key: "TURNING_POINT", label: "TURNING POINTS" },
                    { key: "BLIND_SPOT", label: "BLIND SPOTS" },
                  ] as const
                ).map((tab) => (
                  <button
                    key={tab.key}
                    type="button"
                    onClick={() => setFilterKind(tab.key)}
                    className={`px-2.5 py-1.5 app-kicker border cursor-pointer transition-colors ${
                      filterKind === tab.key
                        ? "border-seal bg-seal text-[#fffaf0]"
                        : "border-line text-muted hover:text-paper"
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
            </div>

            {findingsLoading ? (
              <div className="p-6 space-y-4">
                <div className="h-24 bg-ink-soft border border-line animate-pulse" />
                <div className="h-24 bg-ink-soft border border-line animate-pulse" />
              </div>
            ) : filteredFindings.length === 0 ? (
              <div className="p-10 text-center space-y-3">
                <p className="font-serif text-xl text-paper">
                  No insights generated yet for this tab.
                </p>
                <p className="text-sm text-muted">
                  Click &ldquo;Generate Insights&rdquo; above to analyse your uploaded files and monthly activity.
                </p>
              </div>
            ) : (
              <div className="divide-y divide-line">
                {filteredFindings.map((finding) => {
                  const isChallengeOpen = openChallengeId === finding.id;
                  const isBlindSpot = finding.kind === "BLIND_SPOT";

                  return (
                    <div key={finding.id} className="p-6 space-y-4">
                      {/* Row Header */}
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div className="flex flex-wrap items-center gap-2.5">
                          <span
                            className={`app-kicker ${
                              isBlindSpot ? "text-seal-light" : "text-muted"
                            }`}
                          >
                            {finding.kind.replace("_", " ")} / {finding.evidence_strength} EVIDENCE / V{finding.version}
                          </span>

                          <span
                            className={`app-kicker px-2 py-0.5 border ${
                              finding.status === "ACCEPTED"
                                ? "border-success text-success"
                                : finding.status === "REVISED"
                                ? "border-seal text-seal-light"
                                : "border-line text-muted"
                            }`}
                          >
                            {finding.status}
                          </span>

                          {finding.contains_private_evidence && (
                            <span className="app-kicker px-2 py-0.5 border border-danger text-danger inline-flex items-center gap-1">
                              <Lock className="w-2.5 h-2.5" />
                              PRIVATE SOURCE
                            </span>
                          )}
                        </div>

                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() =>
                              setOpenChallengeId(isChallengeOpen ? null : finding.id)
                            }
                            className={`px-3 py-1.5 app-kicker border cursor-pointer transition-colors ${
                              isChallengeOpen
                                ? "border-seal bg-seal text-[#fffaf0]"
                                : "border-line text-paper hover:border-seal"
                            }`}
                          >
                            {isChallengeOpen ? "Close" : "Push Back"}
                          </button>

                          <button
                            type="button"
                            disabled={statusMutation.isPending}
                            onClick={() =>
                              statusMutation.mutate({
                                findingId: finding.id,
                                status: finding.status === "ACCEPTED" ? "PROPOSED" : "ACCEPTED",
                              })
                            }
                            className={`px-3 py-1.5 app-kicker border cursor-pointer transition-colors ${
                              finding.status === "ACCEPTED"
                                ? "border-success text-success bg-ink"
                                : "border-line text-muted hover:text-paper"
                            }`}
                          >
                            {finding.status === "ACCEPTED" ? "Accepted ✓" : "Accept"}
                          </button>
                        </div>
                      </div>

                      {/* Title & Serif Thesis */}
                      <div className="space-y-2">
                        <h2 className="font-mono text-xs uppercase tracking-wider text-muted">
                          {finding.title}
                        </h2>
                        <p className="font-serif text-xl md:text-[22px] leading-snug text-paper">
                          {finding.thesis}
                        </p>
                      </div>

                      {/* Citations + Missing Data Note */}
                      <div className="space-y-2 pt-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="app-kicker text-muted">BASED ON:</span>
                          {finding.cited_atom_ids.length === 0 ? (
                            <span className="font-mono text-xs text-muted">No specific entries linked</span>
                          ) : (
                            finding.cited_atom_ids.map((code) => (
                              <button
                                key={code}
                                type="button"
                                onClick={() => setSelectedRefCode(code)}
                                className={`font-mono text-xs px-2 py-0.5 border cursor-pointer transition-colors ${
                                  selectedRefCode === code
                                    ? "border-seal bg-seal text-[#fffaf0]"
                                    : "border-line bg-ink text-seal-light hover:border-seal"
                                }`}
                              >
                                [{code}]
                              </button>
                            ))
                          )}
                        </div>

                        <p className="text-xs text-muted border-l border-line pl-3">
                          <span className="font-mono uppercase text-[10px] tracking-wider text-paper/70 mr-1.5">
                            What&apos;s missing:
                          </span>
                          {finding.epistemic_caveat}
                        </p>
                      </div>

                      {/* Inline Challenge Tension Panel */}
                      <AnimatePresence>
                        {isChallengeOpen && (
                          <motion.div
                            initial={{ opacity: 0, y: 6 }}
                            animate={{ opacity: 1, y: 0 }}
                            exit={{ opacity: 0, y: 4 }}
                            transition={{ duration: 0.2 }}
                            className="mt-4 border border-seal/60 bg-ink-soft"
                          >
                            <div className="grid grid-cols-1 md:grid-cols-12 divide-y md:divide-y-0 md:divide-x divide-line">
                              {/* Left: What your data shows + revision history */}
                              <div className="md:col-span-6 p-5 space-y-3">
                                <span className="app-kicker text-muted block">
                                  WHAT YOUR DATA SHOWS (V{finding.version})
                                </span>
                                <p className="text-sm text-paper/90 leading-relaxed">
                                  {finding.thesis}
                                </p>

                                {finding.revisions && finding.revisions.length > 0 && (
                                  <div className="pt-3 border-t border-line space-y-3">
                                    <span className="app-kicker text-seal-light block">
                                      UPDATE HISTORY ({finding.revisions.length})
                                    </span>
                                    {finding.revisions.map((rev) => (
                                      <div key={rev.id} className="space-y-1.5 text-xs border-l-2 border-seal pl-3">
                                        <div className="flex items-center justify-between">
                                          <span className="app-kicker text-paper">
                                            {rev.outcome === "REVISED" ? "UPDATED" : "KEPT AS-IS"} · V{rev.version}
                                          </span>
                                        </div>
                                        <p className="text-muted italic">
                                          &ldquo;{rev.user_challenge}&rdquo;
                                        </p>
                                        <p className="text-paper/90">{rev.assistant_response}</p>
                                        {rev.outcome === "REVISED" && rev.previous_thesis !== rev.new_thesis && (
                                          <p className="font-mono text-[11px] text-muted pt-1">
                                            Earlier version: {rev.previous_thesis}
                                          </p>
                                        )}
                                      </div>
                                    ))}
                                  </div>
                                )}
                              </div>

                              {/* Right: Your side of the story */}
                              <div className="md:col-span-6 p-5 space-y-3">
                                <span className="app-kicker text-seal-light block">
                                  YOUR SIDE OF THE STORY
                                </span>
                                <textarea
                                  rows={4}
                                  value={challengeInputs[finding.id] ?? ""}
                                  onChange={(e) =>
                                    setChallengeInputs((prev) => ({
                                      ...prev,
                                      [finding.id]: e.target.value,
                                    }))
                                  }
                                  placeholder="Explain what your files didn't capture (e.g. 'August was a planned 3-week launch and I rested in September') or point out what feels wrong..."
                                  className="w-full bg-ink border border-line p-3 text-sm text-paper placeholder:text-muted/50"
                                />
                                <div className="flex items-center justify-between gap-3">
                                  <span className="font-mono text-[10px] text-muted">
                                    Updating marks your Plan &amp; Story for refresh
                                  </span>
                                  <button
                                    type="button"
                                    disabled={
                                      challengeMutation.isPending ||
                                      !(challengeInputs[finding.id] ?? "").trim()
                                    }
                                    onClick={() =>
                                      challengeMutation.mutate({
                                        findingId: finding.id,
                                        userChallenge: challengeInputs[finding.id] ?? "",
                                      })
                                    }
                                    className="seal-action"
                                  >
                                    {challengeMutation.isPending
                                      ? "Checking..."
                                      : "Update Insight →"}
                                  </button>
                                </div>
                              </div>
                            </div>
                          </motion.div>
                        )}
                      </AnimatePresence>
                    </div>
                  );
                })}
              </div>
            )}
          </section>

          {/* Ask About Your Year */}
          <section className="product-panel p-6 space-y-6">
            <div className="space-y-2">
              <div className="flex items-center gap-2">
                <MessageSquare className="w-4 h-4 text-seal-light" />
                <span className="app-kicker text-seal-light">
                  ASK ABOUT YOUR YEAR
                </span>
              </div>
              <p className="text-sm text-muted">
                Ask any question about your months, habits, expenses, or quiet stretches. Answers cite your actual entries.
              </p>
            </div>

            <form onSubmit={handleAskSubmit} className="space-y-3">
              <div className="flex flex-col sm:flex-row gap-3">
                <input
                  type="text"
                  value={questionInput}
                  onChange={(e) => setQuestionInput(e.target.value)}
                  placeholder="Ask a question about your year..."
                  className="flex-1 bg-ink border border-line px-4 py-3 text-sm text-paper placeholder:text-muted/50"
                />
                <button
                  type="submit"
                  disabled={askMutation.isPending || !questionInput.trim()}
                  className="seal-action shrink-0"
                >
                  {askMutation.isPending ? "Checking..." : "Ask →"}
                </button>
              </div>

              <div className="flex flex-wrap gap-x-5 gap-y-1.5 pt-1">
                {EXAMPLE_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => setQuestionInput(q)}
                    className="text-xs text-muted hover:text-seal-light underline underline-offset-4 cursor-pointer text-left"
                  >
                    &ldquo;{q}&rdquo;
                  </button>
                ))}
              </div>
            </form>

            {/* Q&A Thread */}
            <div className="space-y-4 pt-2 border-t border-line">
              {qaLoading ? (
                <div className="h-20 bg-ink-soft border border-line animate-pulse" />
              ) : qaMessages.length === 0 ? (
                <p className="font-mono text-xs text-muted">
                  No questions asked yet. Pick an example above or type your own question.
                </p>
              ) : (
                qaMessages.map((msg) =>
                  msg.role === "USER" ? (
                    <div key={msg.id} className="pt-3">
                      <span className="app-kicker text-muted block mb-1">
                        YOUR QUESTION
                      </span>
                      <p className="font-serif text-lg text-paper">{msg.content}</p>
                    </div>
                  ) : (
                    <div
                      key={msg.id}
                      className="bg-ink-soft border border-line p-5 space-y-3"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="app-kicker text-seal-light">
                          ANSWER · {msg.evidence_strength ?? "MODERATE"} EVIDENCE
                        </span>
                      </div>

                      <div className="text-sm text-paper/90 leading-relaxed whitespace-pre-wrap">
                        {msg.content}
                      </div>

                      {msg.citations && msg.citations.length > 0 && (
                        <div className="flex flex-wrap items-center gap-2 pt-1">
                          <span className="app-kicker text-muted">BASED ON:</span>
                          {msg.citations.map((code) => (
                            <button
                              key={code}
                              type="button"
                              onClick={() => setSelectedRefCode(code)}
                              className={`font-mono text-xs px-2 py-0.5 border cursor-pointer ${
                                selectedRefCode === code
                                  ? "border-seal bg-seal text-[#fffaf0]"
                                  : "border-line bg-ink text-seal-light hover:border-seal"
                              }`}
                            >
                              [{code}]
                            </button>
                          ))}
                        </div>
                      )}

                      {msg.epistemic_caveat && (
                        <p className="text-xs text-muted border-l border-seal/60 pl-3">
                          <span className="font-mono uppercase text-[10px] tracking-wider text-seal-light mr-1.5">
                            What&apos;s missing:
                          </span>
                          {msg.epistemic_caveat}
                        </p>
                      )}
                    </div>
                  )
                )
              )}
            </div>
          </section>
        </div>

        {/* Fixed Right-Hand Source Viewer Rail */}
        <aside className="lg:col-span-4 lg:sticky lg:top-6 product-panel p-6 space-y-5">
          <div className="border-b border-line pb-4 space-y-1">
            <span className="app-kicker text-seal-light block">
              SOURCE VIEWER
            </span>
            <p className="text-xs text-muted">
              Click any [EV-XXX] tag to read the exact original note, calendar event, or row from your files.
            </p>
          </div>

          {!selectedRefCode ? (
            <div className="py-8 text-center space-y-2">
              <p className="font-serif text-lg text-paper">No entry selected</p>
              <p className="text-xs text-muted">
                Click any [EV-XXX] tag in an insight or answer to verify where it came from.
              </p>
            </div>
          ) : evidenceLoading ? (
            <div className="h-40 bg-ink-soft border border-line animate-pulse" />
          ) : inspectedEvidence ? (
            <div className="space-y-4">
              <div className="flex items-center justify-between gap-2">
                <span className="app-kicker text-paper">
                  ENTRY / {inspectedEvidence.ref_code} · {inspectedEvidence.month_key}
                </span>
                <button
                  type="button"
                  disabled={toggleSourcePrivacyMutation.isPending}
                  onClick={() =>
                    toggleSourcePrivacyMutation.mutate({
                      sourceId: inspectedEvidence.source_id,
                      isPrivate: !inspectedEvidence.is_private,
                    })
                  }
                  className={`px-2.5 py-1 app-kicker border inline-flex items-center gap-1.5 cursor-pointer ${
                    inspectedEvidence.is_private
                      ? "border-danger text-danger bg-ink"
                      : "border-line text-muted hover:text-paper"
                  }`}
                >
                  {inspectedEvidence.is_private ? (
                    <>
                      <Lock className="w-3 h-3" />
                      <span>PRIVATE</span>
                    </>
                  ) : (
                    <>
                      <LockOpen className="w-3 h-3" />
                      <span>SHARED</span>
                    </>
                  )}
                </button>
              </div>

              <div className="bg-ink-soft border border-line p-4 space-y-3">
                <p className="text-sm leading-relaxed text-paper whitespace-pre-wrap">
                  {inspectedEvidence.content}
                </p>
              </div>

              <dl className="grid grid-cols-2 gap-3 pt-2 border-t border-line font-mono text-xs">
                <div>
                  <dt className="app-kicker text-muted">FILE</dt>
                  <dd className="text-paper mt-1 break-all">{inspectedEvidence.source_filename}</dd>
                </div>
                <div>
                  <dt className="app-kicker text-muted">KIND</dt>
                  <dd className="text-paper mt-1">{inspectedEvidence.modality}</dd>
                </div>
                <div>
                  <dt className="app-kicker text-muted">FILE TYPE</dt>
                  <dd className="text-paper mt-1">{inspectedEvidence.source_type}</dd>
                </div>
                <div>
                  <dt className="app-kicker text-muted">VALUE</dt>
                  <dd className="text-paper mt-1">
                    {inspectedEvidence.numeric_value !== null
                      ? inspectedEvidence.numeric_value
                      : "—"}
                  </dd>
                </div>
              </dl>
            </div>
          ) : (
            <p className="text-xs font-mono text-danger">
              Could not load entry {selectedRefCode}.
            </p>
          )}
        </aside>
      </div>
    </div>
  );
}
