"use client";

import Link from "next/link";
import { DragEvent, FormEvent, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Lock, LockOpen, Trash2, Upload, Plus, X, Check } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { useAuthStore } from "@/store/auth";

interface WorkspaceItem {
  id: string;
  title: string;
  mode: string;
  year: number;
  redacted_terms: string[];
  status: string;
}

interface SourceItem {
  id: string;
  filename: string;
  source_type: string;
  is_private: boolean;
  atom_count: number;
  created_at: string;
}

interface TelemetryMonth {
  month_key: string;
  total_atoms: number;
  narrative_count: number;
  meeting_hours: number;
  after_hours_events: number;
  total_spend: number;
  silence_gap_days: number;
  is_thin_evidence: boolean;
}

const MONTH_LABELS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];

export default function LedgerPage() {
  const queryClient = useQueryClient();
  const { token, activeWorkspaceId } = useAuthStore();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [isDragging, setIsDragging] = useState(false);
  const [uploadPrivate, setUploadPrivate] = useState(false);
  const [statusNote, setStatusNote] = useState<string | null>(null);
  const [errorNote, setErrorNote] = useState<string | null>(null);

  // Quick paste form
  const [noteTitle, setNoteTitle] = useState("");
  const [noteDate, setNoteDate] = useState("");
  const [noteType, setNoteType] = useState<"JOURNAL" | "RETRO" | "LOG">("JOURNAL");
  const [notePrivate, setNotePrivate] = useState(false);
  const [noteContent, setNoteContent] = useState("");

  // Redacted terms input
  const [newTerm, setNewTerm] = useState("");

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

  const { data: sources = [], isLoading: sourcesLoading } = useQuery<SourceItem[]>({
    queryKey: ["sources", wsId],
    queryFn: () => apiFetch<SourceItem[]>(`/api/v1/workspaces/${wsId}/sources`),
    enabled: Boolean(token && wsId),
  });

  const { data: telemetry = [], isLoading: telemetryLoading } = useQuery<TelemetryMonth[]>({
    queryKey: ["telemetry", wsId],
    queryFn: () => apiFetch<TelemetryMonth[]>(`/api/v1/workspaces/${wsId}/sources/telemetry`),
    enabled: Boolean(token && wsId),
  });

  const refreshLedger = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["sources", wsId] }),
      queryClient.invalidateQueries({ queryKey: ["telemetry", wsId] }),
      queryClient.invalidateQueries({ queryKey: ["workspaces"] }),
    ]);
  };

  const uploadMutation = useMutation({
    mutationFn: async (files: File[]) => {
      if (!wsId) throw new Error("No active workspace selected.");
      if (files.length === 0) throw new Error("No files selected.");
      const formData = new FormData();
      files.forEach((file) => formData.append("files", file));
      formData.append("is_private", String(uploadPrivate));
      return apiFetch<SourceItem[]>(`/api/v1/workspaces/${wsId}/sources/upload`, {
        method: "POST",
        body: formData,
      });
    },
    onSuccess: async (created) => {
      const totalNewAtoms = created.reduce((acc, s) => acc + s.atom_count, 0);
      setErrorNote(null);
      setStatusNote(
        `Added ${created.length} file${created.length === 1 ? "" : "s"} · ${totalNewAtoms} entries saved.`
      );
      await refreshLedger();
    },
    onError: (err) => {
      setStatusNote(null);
      setErrorNote(err instanceof ApiError ? err.message : "Upload failed. Your existing sources were preserved.");
    },
  });

  const noteMutation = useMutation({
    mutationFn: async () => {
      if (!wsId) throw new Error("No active workspace selected.");
      return apiFetch<SourceItem>(`/api/v1/workspaces/${wsId}/sources/note`, {
        method: "POST",
        body: JSON.stringify({
          title: noteTitle,
          content: noteContent,
          occurred_date: noteDate || null,
          source_type: noteType,
          is_private: notePrivate,
        }),
      });
    },
    onSuccess: async (created) => {
      setErrorNote(null);
      setStatusNote(`Saved '${created.filename}' · ${created.atom_count} entries added.`);
      setNoteTitle("");
      setNoteDate("");
      setNoteContent("");
      setNotePrivate(false);
      await refreshLedger();
    },
    onError: (err) => {
      setStatusNote(null);
      setErrorNote(err instanceof ApiError ? err.message : "Could not save note.");
    },
  });

  const privacyMutation = useMutation({
    mutationFn: async ({ sourceId, isPrivate }: { sourceId: string; isPrivate: boolean }) => {
      return apiFetch<SourceItem>(
        `/api/v1/workspaces/${wsId}/sources/${sourceId}/privacy`,
        {
          method: "PATCH",
          body: JSON.stringify({ is_private: isPrivate }),
        }
      );
    },
    onSuccess: async (updated) => {
      setErrorNote(null);
      setStatusNote(
        updated.is_private
          ? `Locked '${updated.filename}' as PRIVATE (hidden from shared stories).`
          : `Set '${updated.filename}' as SHARED.`
      );
      await refreshLedger();
    },
    onError: (err) => {
      setErrorNote(err instanceof ApiError ? err.message : "Failed to update privacy state.");
    },
  });

  const deleteMutation = useMutation({
    mutationFn: async (sourceId: string) => {
      return apiFetch<void>(`/api/v1/workspaces/${wsId}/sources/${sourceId}`, {
        method: "DELETE",
      });
    },
    onSuccess: async () => {
      setErrorNote(null);
      setStatusNote("File removed and monthly summary updated.");
      await refreshLedger();
    },
    onError: (err) => {
      setErrorNote(err instanceof ApiError ? err.message : "Failed to remove source.");
    },
  });

  const redactedMutation = useMutation({
    mutationFn: async (terms: string[]) => {
      return apiFetch<WorkspaceItem>(`/api/v1/workspaces/${wsId}/redacted-terms`, {
        method: "PATCH",
        body: JSON.stringify({ redacted_terms: terms }),
      });
    },
    onSuccess: async () => {
      setErrorNote(null);
      setNewTerm("");
      await queryClient.invalidateQueries({ queryKey: ["workspaces"] });
    },
    onError: (err) => {
      setErrorNote(err instanceof ApiError ? err.message : "Failed to update redacted terms.");
    },
  });

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      const droppedFiles = Array.from(e.dataTransfer.files);
      uploadMutation.mutate(droppedFiles);
    }
  };

  const handleNoteSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!noteTitle.trim() || !noteContent.trim()) return;
    noteMutation.mutate();
  };

  const handleAddTerm = (e: FormEvent) => {
    e.preventDefault();
    const cleaned = newTerm.trim();
    if (!cleaned || !activeWorkspace) return;
    const updated = Array.from(new Set([...(activeWorkspace.redacted_terms || []), cleaned]));
    redactedMutation.mutate(updated);
  };

  const handleRemoveTerm = (termToRemove: string) => {
    if (!activeWorkspace) return;
    const updated = (activeWorkspace.redacted_terms || []).filter((t) => t !== termToRemove);
    redactedMutation.mutate(updated);
  };

  const { totalAtoms, privateSourcesCount } = useMemo(() => {
    let atoms = 0;
    let priv = 0;
    for (const s of sources) {
      atoms += s.atom_count;
      if (s.is_private) priv += 1;
    }
    return { totalAtoms: atoms, privateSourcesCount: priv };
  }, [sources]);

  const { telemetryByMonth, maxMonthAtoms } = useMemo(() => {
    const map = new Map<string, TelemetryMonth>();
    let maxVal = 1;
    for (const m of telemetry) {
      map.set(m.month_key, m);
      if (m.total_atoms > maxVal) maxVal = m.total_atoms;
    }
    return { telemetryByMonth: map, maxMonthAtoms: maxVal };
  }, [telemetry]);

  return (
    <div className="space-y-10">
      {/* Page opening */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-6 border-b border-line pb-8">
        <div className="space-y-3">
          <span className="app-kicker text-seal-light block">
            01 / MY FILES · {activeWorkspace ? `${activeWorkspace.mode} ${activeWorkspace.year}` : "LOADING"}
          </span>
          <h1 className="app-display text-4xl md:text-5xl text-paper">
            Bring the raw <span className="italic text-seal-light">record</span> of your year.
          </h1>
          <p className="text-sm md:text-base text-muted max-w-2xl">
            Upload your calendars, journal notes, expense CSVs, or team updates. Mark anything personal as Private before analysing.
          </p>
          <p className="app-kicker text-muted pt-1">
            {sources.length} FILES · {totalAtoms} ENTRIES · {privateSourcesCount} MARKED PRIVATE
          </p>
        </div>

        <Link href="/reckoning" className="seal-action shrink-0">
          View Insights →
        </Link>
      </div>

      {/* Feedback status line */}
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

      {/* 12-Month Activity & Gaps Strip */}
      <section className="product-panel p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-line pb-4">
          <div className="space-y-1">
            <span className="app-kicker text-paper block">
              MONTH-BY-MONTH ACTIVITY
            </span>
            <p className="text-xs text-muted">
              Each number shows how many entries (events, notes, or rows) were found for that month. Months with fewer than 3 entries show LOW DATA.
            </p>
          </div>
          <div className="flex items-center gap-5">
            <span className="app-kicker text-muted">
              ■ GOOD DATA (3+ ENTRIES)
            </span>
            <span className="app-kicker text-seal-light">
              □ LOW DATA / QUIET MONTH
            </span>
          </div>
        </div>

        {telemetryLoading ? (
          <div className="grid grid-cols-3 sm:grid-cols-6 lg:grid-cols-12 gap-3">
            {MONTH_LABELS.map((label) => (
              <div key={label} className="h-28 bg-ink-soft border border-line animate-pulse" />
            ))}
          </div>
        ) : (
          <div className="grid grid-cols-3 sm:grid-cols-4 md:grid-cols-6 lg:grid-cols-12 gap-2.5">
            {MONTH_LABELS.map((label, idx) => {
              const monthKey = `${activeWorkspace?.year ?? 2026}-${String(idx + 1).padStart(2, "0")}`;
              const row = telemetryByMonth.get(monthKey);
              const atomsCount = row?.total_atoms ?? 0;
              const isThin = row ? row.is_thin_evidence : true;
              const hasSilence = row ? row.silence_gap_days >= 20 && row.narrative_count <= 1 : false;
              const barPct = atomsCount > 0 ? Math.max(14, Math.round((atomsCount / maxMonthAtoms) * 100)) : 4;

              return (
                <div
                  key={monthKey}
                  className={`p-3 border flex flex-col justify-between min-h-[126px] ${
                    isThin || hasSilence
                      ? "bg-ink border-seal/60"
                      : "bg-ink-soft border-line"
                  }`}
                >
                  <div className="flex items-center justify-between gap-1">
                    <span className="app-kicker text-paper">{label}</span>
                    <span className="font-mono text-[11px] text-muted">{atomsCount}</span>
                  </div>

                  <div className="my-2 h-10 flex items-end">
                    <div
                      style={{ height: `${barPct}%` }}
                      className={`w-full transition-all ${
                        isThin ? "bg-seal/35 border border-seal" : "bg-paper/75"
                      }`}
                    />
                  </div>

                  <div className="space-y-1 border-t border-line pt-2">
                    <div className="font-mono text-[10px] text-muted">
                      {row && row.meeting_hours > 0 ? `${row.meeting_hours}h mtg` : "0h mtg"}
                    </div>
                    {isThin ? (
                      <span className="app-kicker text-seal-light block">
                        LOW DATA · &lt;3
                      </span>
                    ) : hasSilence ? (
                      <span className="app-kicker text-seal-light block">
                        QUIET · {row?.silence_gap_days}D
                      </span>
                    ) : (
                      <span className="app-kicker text-success block">
                        GOOD DATA
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Main two-zone Ledger workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Left: Upload & Quick Note Paste */}
        <div className="lg:col-span-5 space-y-6">
          {/* File Dropzone */}
          <section className="product-panel p-6 space-y-5">
            <div className="space-y-1">
              <span className="app-kicker text-seal-light block">
                UPLOAD FILES
              </span>
              <p className="text-xs text-muted">
                Read directly in memory—supported: .ics, .csv, .md, .txt, .pdf, .docx
              </p>
            </div>

            <div
              onDragOver={(e) => {
                e.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  fileInputRef.current?.click();
                }
              }}
              className={`border border-dashed p-8 text-center cursor-pointer transition-colors space-y-3 ${
                isDragging
                  ? "border-seal bg-ink-soft"
                  : "border-line bg-ink hover:border-paper/40"
              }`}
            >
              <Upload className="w-5 h-5 mx-auto text-seal-light" />
              <div className="space-y-1">
                <p className="text-sm text-paper">
                  {uploadMutation.isPending
                    ? "Parsing and indexing in memory..."
                    : "Drop files here or click to select"}
                </p>
                <p className="font-mono text-[11px] text-muted">
                  Calendars (.ics) · Expenses/Logs (.csv) · Journals (.md, .txt, .pdf, .docx)
                </p>
              </div>
              <input
                ref={fileInputRef}
                type="file"
                multiple
                accept=".ics,.csv,.md,.txt,.pdf,.docx"
                className="hidden"
                onChange={(e) => {
                  if (e.target.files && e.target.files.length > 0) {
                    const selectedFiles = Array.from(e.target.files);
                    e.target.value = "";
                    uploadMutation.mutate(selectedFiles);
                  }
                }}
              />
            </div>

            <label className="flex items-center gap-2.5 cursor-pointer text-xs text-muted">
              <input
                type="checkbox"
                checked={uploadPrivate}
                onChange={(e) => setUploadPrivate(e.target.checked)}
                className="accent-seal"
              />
              <span className="font-mono">
                LOCK NEW UPLOADS AS PRIVATE (excluded from shareable monographs)
              </span>
            </label>
          </section>

          {/* Quick Paste Journal Note */}
          <section className="product-panel p-6 space-y-4">
            <span className="app-kicker text-paper block">
              QUICK PASTE ENTRY
            </span>
            <form onSubmit={handleNoteSubmit} className="space-y-3.5">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="space-y-1">
                  <label htmlFor="noteTitle" className="app-kicker text-muted block">
                    Title
                  </label>
                  <input
                    id="noteTitle"
                    type="text"
                    required
                    value={noteTitle}
                    onChange={(e) => setNoteTitle(e.target.value)}
                    placeholder="August Burnout Note"
                    className="w-full bg-ink border border-line px-3 py-2 text-sm text-paper placeholder:text-muted/50"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="noteDate" className="app-kicker text-muted block">
                    Date (Optional)
                  </label>
                  <input
                    id="noteDate"
                    type="date"
                    value={noteDate}
                    onChange={(e) => setNoteDate(e.target.value)}
                    className="w-full bg-ink border border-line px-3 py-2 text-sm text-paper font-mono"
                  />
                </div>
              </div>

              <div className="flex items-center justify-between gap-4">
                <div className="flex items-center gap-2">
                  {(["JOURNAL", "RETRO", "LOG"] as const).map((t) => (
                    <button
                      key={t}
                      type="button"
                      onClick={() => setNoteType(t)}
                      className={`px-2.5 py-1 app-kicker border cursor-pointer ${
                        noteType === t
                          ? "border-seal text-paper bg-ink-soft"
                          : "border-line text-muted hover:text-paper"
                      }`}
                    >
                      {t}
                    </button>
                  ))}
                </div>

                <label className="flex items-center gap-2 cursor-pointer font-mono text-xs text-muted">
                  <input
                    type="checkbox"
                    checked={notePrivate}
                    onChange={(e) => setNotePrivate(e.target.checked)}
                    className="accent-seal"
                  />
                  <span>PRIVATE</span>
                </label>
              </div>

              <textarea
                required
                rows={4}
                value={noteContent}
                onChange={(e) => setNoteContent(e.target.value)}
                placeholder="Paste a dated journal excerpt, retrospective reflection, or project note..."
                className="w-full bg-ink border border-line p-3 text-sm text-paper placeholder:text-muted/50 leading-relaxed"
              />

              <button
                type="submit"
                disabled={noteMutation.isPending}
                className="ghost-action w-full"
              >
                {noteMutation.isPending ? "Indexing Note..." : "Add Note to Ledger →"}
              </button>
            </form>
          </section>
        </div>

        {/* Right: Ruled Source Register + Redacted Terms */}
        <div className="lg:col-span-7 space-y-6">
          <section className="product-panel">
            <div className="px-6 py-4 border-b border-line flex items-center justify-between">
              <span className="app-kicker text-paper">
                YOUR UPLOADED FILES ({sources.length})
              </span>
              <span className="app-kicker text-muted">
                PRIVACY CONTROLS
              </span>
            </div>

            {sourcesLoading ? (
              <div className="p-6 space-y-3">
                <div className="h-10 bg-ink-soft border border-line animate-pulse" />
                <div className="h-10 bg-ink-soft border border-line animate-pulse" />
              </div>
            ) : sources.length === 0 ? (
              <div className="p-8 text-center space-y-2">
                <p className="font-serif text-lg text-paper">
                  No files uploaded yet.
                </p>
                <p className="text-sm text-muted">
                  Upload a calendar (.ics), expense CSV, or paste a few journal notes on the left to get started.
                </p>
              </div>
            ) : (
              <div className="divide-y divide-line">
                {sources.map((src) => (
                  <div
                    key={src.id}
                    className="px-6 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4 hover:bg-ink-soft/60 transition-colors"
                  >
                    <div className="space-y-1 min-w-0">
                      <div className="flex items-center gap-2.5 flex-wrap">
                        <span className="app-kicker px-2 py-0.5 border border-line text-muted">
                          {src.source_type}
                        </span>
                        <span className="text-sm font-medium text-paper truncate">
                          {src.filename}
                        </span>
                      </div>
                      <p className="font-mono text-xs text-muted">
                        {src.atom_count} entr{src.atom_count === 1 ? "y" : "ies"} found
                      </p>
                    </div>

                    <div className="flex items-center gap-3 shrink-0">
                      <button
                        type="button"
                        disabled={privacyMutation.isPending}
                        onClick={() =>
                          privacyMutation.mutate({
                            sourceId: src.id,
                            isPrivate: !src.is_private,
                          })
                        }
                        className={`px-3 py-1.5 app-kicker border flex items-center gap-1.5 cursor-pointer transition-colors ${
                          src.is_private
                            ? "border-danger text-danger bg-ink"
                            : "border-line text-muted hover:text-paper"
                        }`}
                      >
                        {src.is_private ? (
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

                      <button
                        type="button"
                        aria-label={`Delete ${src.filename}`}
                        disabled={deleteMutation.isPending}
                        onClick={() => deleteMutation.mutate(src.id)}
                        className="p-2 border border-line text-muted hover:text-danger hover:border-danger cursor-pointer transition-colors"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Words to Always Hide */}
          <section className="product-panel p-6 space-y-4">
            <div className="space-y-1">
              <span className="app-kicker text-paper block">
                WORDS TO ALWAYS HIDE
              </span>
              <p className="text-xs text-muted">
                Add names, clinics, or personal topics you never want appearing in any shared year-in-review story.
              </p>
            </div>

            <form onSubmit={handleAddTerm} className="flex gap-2">
              <input
                type="text"
                value={newTerm}
                onChange={(e) => setNewTerm(e.target.value)}
                placeholder="Add a word or name to hide (e.g. clinic name, person, medicine)..."
                className="flex-1 bg-ink border border-line px-3.5 py-2 text-sm text-paper placeholder:text-muted/50"
              />
              <button
                type="submit"
                disabled={redactedMutation.isPending || !newTerm.trim()}
                className="ghost-action shrink-0"
              >
                <Plus className="w-3.5 h-3.5" />
                <span>Add</span>
              </button>
            </form>

            <div className="flex flex-wrap gap-2 pt-1">
              {(activeWorkspace?.redacted_terms ?? []).length === 0 ? (
                <span className="font-mono text-xs text-muted">
                  No hidden words added yet.
                </span>
              ) : (
                (activeWorkspace?.redacted_terms ?? []).map((term) => (
                  <span
                    key={term}
                    className="inline-flex items-center gap-2 px-2.5 py-1 bg-ink border border-line font-mono text-xs text-paper"
                  >
                    <span>{term}</span>
                    <button
                      type="button"
                      aria-label={`Remove ${term}`}
                      onClick={() => handleRemoveTerm(term)}
                      className="text-muted hover:text-danger cursor-pointer"
                    >
                      <X className="w-3 h-3" />
                    </button>
                  </span>
                ))
              )}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
