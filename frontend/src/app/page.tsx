"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { motion } from "framer-motion";
import { ArrowRight, ArrowUpRight } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { AuthUser, useAuthStore } from "@/store/auth";

interface TokenResponse {
  access_token: string;
  user: AuthUser;
}

type PreviewTab = "ledger" | "reckoning" | "monograph";

const PREVIEW_CONTENT: Record<
  PreviewTab,
  {
    kicker: string;
    status: string;
    quote: string;
    sublabel: string;
    detail: string;
    footerLeft: string;
    footerRight: string;
  }
> = {
  ledger: {
    kicker: "01 / MY FILES · 2026 PERSONAL",
    status: "2 PRIVATE LOCKED",
    quote:
      "August carried 114 meeting hours and a 26-day quiet gap with no journal notes.",
    sublabel: "MONTH-BY-MONTH COVERAGE",
    detail: "AUG · NO NOTES (26D) · PRIVATE HEALTH NOTES HIDDEN",
    footerLeft: "4 FILES ADDED · 142 ENTRIES",
    footerRight: "LOCAL PRIVACY LOCK",
  },
  reckoning: {
    kicker: "BLIND SPOT / Q3 / STRONG EVIDENCE",
    status: "V1 → UPDATED",
    quote:
      "Recurring Tuesday/Thursday calls took 38% of your mornings while your stated goal was deep focus work.",
    sublabel: "BASED ON THESE ENTRIES",
    detail: "[EV-014] AUG CALENDAR · [EV-019] Q3 NOTES · [EV-031] QUIET MONTH",
    footerLeft: "DATA ↔ YOUR SIDE",
    footerRight: "HONEST ABOUT GAPS",
  },
  monograph: {
    kicker: "YEAR-IN-REVIEW STORY · PRINT EDITION",
    status: "0 LEAKS FOUND",
    quote:
      "A calmer year with fewer commitments, starting with cutting recurring meetings before January 15.",
    sublabel: "PRIVACY CHECK",
    detail: "12 PRIVATE ENTRIES HIDDEN · 3 WORDS BLOCKED · SHARE LINK READY",
    footerLeft: "AUDIENCE / CLOSE CIRCLE",
    footerRight: "SHAREABLE /S/[SLUG]",
  },
};

const METHOD_STEPS = [
  {
    num: "01",
    title: "Bring your real files",
    description:
      "Upload calendars (.ics), expense CSVs, journal notes, or team updates. Mark anything personal as Private before analysis.",
  },
  {
    num: "02",
    title: "Spot patterns & push back",
    description:
      "See habits, turning points, blind spots, and quiet months—inspect the exact source lines, or push back where AI missed context.",
  },
  {
    num: "03",
    title: "Leave with a plan & private-safe story",
    description:
      "Turn insights into Keep / Stop / Change commitments and a shareable year-in-review story with zero private entries exposed.",
  },
];

export default function LandingPage() {
  const router = useRouter();
  const setSession = useAuthStore((s) => s.setSession);
  const [activeTab, setActiveTab] = useState<PreviewTab>("reckoning");
  const [demoLoading, setDemoLoading] = useState(false);
  const [demoError, setDemoError] = useState<string | null>(null);

  const handleDemoLogin = async () => {
    setDemoLoading(true);
    setDemoError(null);
    try {
      const res = await apiFetch<TokenResponse>("/api/v1/auth/demo", {
        method: "POST",
        skipAuth: true,
      });
      setSession(res.access_token, res.user);
      router.push("/ledger");
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.message
          : "Backend unavailable. Start the API and seed the demo workspace.";
      setDemoError(message);
    } finally {
      setDemoLoading(false);
    }
  };

  const preview = PREVIEW_CONTENT[activeTab];

  return (
    <div className="min-h-screen bg-ink text-paper flex flex-col">
      {/* Top editorial bar */}
      <header className="w-full border-b border-line sticky top-0 z-30 bg-ink/95 backdrop-blur-sm">
        <div className="max-w-[1440px] mx-auto px-6 md:px-12 lg:px-20 h-[72px] flex items-center justify-between gap-6">
          <Link href="/" className="flex items-center gap-3 shrink-0">
            <span className="w-7 h-7 border border-line bg-ink-raised flex items-center justify-center font-serif text-sm text-seal-light">
              R
            </span>
            <span className="font-serif text-lg tracking-tight text-paper">
              Reflections
            </span>
          </Link>

          <nav className="hidden md:flex items-center gap-8 text-xs text-muted">
            <a href="#method" className="hover:text-paper transition-colors">
              Method
            </a>
            <a href="#privacy" className="hover:text-paper transition-colors">
              Privacy
            </a>
            <a href="#outputs" className="hover:text-paper transition-colors">
              Outcomes
            </a>
          </nav>

          <div className="flex items-center gap-5 md:gap-7 shrink-0">
            <Link
              href="/login"
              className="app-kicker text-muted hover:text-paper transition-colors"
            >
              Sign In
            </Link>
            <Link
              href="/signup"
              className="hidden sm:inline app-kicker text-muted hover:text-paper transition-colors"
            >
              Sign Up
            </Link>
            <button
              type="button"
              onClick={handleDemoLogin}
              disabled={demoLoading}
              className="seal-action"
            >
              {demoLoading ? "Opening..." : "Try Demo →"}
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1">
        {/* Band 1: Single-viewport Hero */}
        <section className="min-h-[calc(100vh-72px)] flex items-center border-b border-line">
          <div className="w-full max-w-[1440px] mx-auto px-6 md:px-12 lg:px-20 py-12 lg:py-16">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-16 items-center">
              {/* Left thesis column */}
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.45 }}
                className="lg:col-span-6 space-y-7"
              >
                <div className="flex items-center gap-2.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-seal inline-block" />
                  <span className="app-kicker text-muted">
                    Honest reflection, grounded in your records
                  </span>
                </div>

                <h1 className="app-display text-5xl sm:text-6xl xl:text-[76px] text-paper">
                  An honest
                  <br />
                  <span className="italic text-seal-light">account</span> of the
                  <br />
                  year you lived.
                </h1>

                <p className="text-base md:text-[17px] leading-relaxed text-muted max-w-xl">
                  Upload your calendars, journal notes, expense sheets, and team
                  updates. Spot real habits and quiet gaps, push back where AI
                  misses context, and leave with next year&apos;s plan and a
                  private-safe story.
                </p>

                <div className="flex flex-wrap items-center gap-4 pt-1">
                  <Link href="/signup" className="seal-action">
                    Start Your Year Review →
                  </Link>
                  <button
                    type="button"
                    onClick={handleDemoLogin}
                    disabled={demoLoading}
                    className="ghost-action"
                  >
                    {demoLoading ? "Opening Demo..." : "Try Demo Workspace →"}
                  </button>
                  <a
                    href="#method"
                    className="app-kicker text-muted hover:text-paper transition-colors px-2 py-2"
                  >
                    See the Method ›
                  </a>
                </div>

                {demoError && (
                  <p
                    role="alert"
                    className="border-l-2 border-danger pl-3 text-xs font-mono text-danger"
                  >
                    {demoError}
                  </p>
                )}

                <div className="pt-5 border-t border-line flex flex-wrap items-center gap-x-8 gap-y-2">
                  <span className="app-kicker text-muted">
                    <span className="text-success mr-2">✓</span>
                    Private by design · 0 leaks
                  </span>
                  <span className="app-kicker text-muted">
                    Personal &amp; Team Workspaces
                  </span>
                </div>
              </motion.div>

              {/* Right editorial specimen panel */}
              <motion.div
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.5, delay: 0.08 }}
                className="lg:col-span-6"
              >
                <div className="editorial-panel">
                  <div className="px-4 py-3 border-b border-line flex items-center justify-between">
                    <div className="flex items-center gap-1.5">
                      <span className="w-2 h-2 rounded-full bg-seal" />
                      <span className="w-2 h-2 rounded-full bg-paper/20" />
                      <span className="w-2 h-2 rounded-full bg-paper/20" />
                    </div>
                    <span className="app-kicker text-muted">
                      Reflections / Workspace
                    </span>
                  </div>

                  <div className="grid grid-cols-3 border-b border-line">
                    {(
                      [
                        { key: "ledger", label: "01 My Files" },
                        { key: "reckoning", label: "02 Insights" },
                        { key: "monograph", label: "03 Plan & Story" },
                      ] as const
                    ).map((tab) => {
                      const isActive = activeTab === tab.key;
                      return (
                        <button
                          key={tab.key}
                          type="button"
                          onClick={() => setActiveTab(tab.key)}
                          className={`py-3 px-3 app-kicker text-center transition-colors border-r last:border-r-0 border-line cursor-pointer ${
                            isActive
                              ? "bg-seal text-[#fffaf0]"
                              : "bg-ink-raised text-muted hover:text-paper"
                          }`}
                        >
                          {tab.label}
                        </button>
                      );
                    })}
                  </div>

                  <div className="p-6 md:p-8 space-y-6 bg-ink-soft">
                    <div className="flex items-center justify-between gap-4">
                      <span className="app-kicker text-seal-light">
                        {preview.kicker}
                      </span>
                      <span className="app-kicker px-2 py-1 border border-line text-muted">
                        {preview.status}
                      </span>
                    </div>

                    <p className="font-serif text-xl md:text-2xl leading-snug text-paper border-b border-line pb-6">
                      {preview.quote}
                    </p>

                    <div className="space-y-2">
                      <span className="app-kicker text-muted block">
                        {preview.sublabel}
                      </span>
                      <p className="font-mono text-xs text-paper/80 tracking-wide leading-relaxed">
                        {preview.detail}
                      </p>
                    </div>

                    <div className="pt-4 border-t border-line flex items-center justify-between gap-4">
                      <span className="app-kicker text-muted">
                        {preview.footerLeft}
                      </span>
                      <span className="app-kicker text-muted">
                        {preview.footerRight}
                      </span>
                    </div>
                  </div>
                </div>
              </motion.div>
            </div>
          </div>
        </section>

        {/* Band 2: Three-Step Ruled Register */}
        <section id="method" className="bg-ink py-24 border-b border-line">
          <div className="max-w-[1440px] mx-auto px-6 md:px-12 lg:px-20">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-16 items-start">
              <div className="lg:col-span-5 space-y-4">
                <span className="app-kicker text-seal-light block">
                  THE METHOD
                </span>
                <h2 className="app-display text-4xl md:text-5xl text-paper">
                  Three steps to make an honest year review.
                </h2>
              </div>

              <div className="lg:col-span-7 divide-y divide-line border-t border-b border-line">
                {METHOD_STEPS.map((step) => (
                  <div
                    key={step.num}
                    className="py-7 flex items-start justify-between gap-6 group"
                  >
                    <div className="flex items-start gap-6">
                      <span className="app-kicker text-seal-light pt-1.5 shrink-0">
                        {step.num}
                      </span>
                      <div className="space-y-1.5">
                        <h3 className="font-serif text-xl text-paper">
                          {step.title}
                        </h3>
                        <p className="text-sm text-muted leading-relaxed max-w-xl">
                          {step.description}
                        </p>
                      </div>
                    </div>
                    <ArrowRight className="w-4 h-4 text-muted group-hover:text-seal-light transition-colors shrink-0 mt-1" />
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* Band 3: Full-Bleed Vellum Band with Tilted Specimen */}
        <section id="privacy" className="bg-vellum text-ink py-24">
          <div className="max-w-[1440px] mx-auto px-6 md:px-12 lg:px-20">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-16 items-center">
              <div className="lg:col-span-5 space-y-5">
                <span className="app-kicker text-seal-deep block">
                  BUILT FOR TRUST
                </span>
                <h2 className="app-display text-4xl md:text-5xl text-ink">
                  Less guesswork between your notes and the truth.
                </h2>
                <p className="text-sm md:text-base text-ink/75 leading-relaxed max-w-md">
                  Every insight links back to the exact line in your files, admits
                  plainly when a month has low data, and locks private entries
                  before any story is shared.
                </p>
              </div>

              <div className="lg:col-span-7">
                <div className="bg-ink-soft text-paper border border-ink/20 p-8 md:p-10 shadow-[18px_20px_0_rgba(207,77,60,0.68)] lg:-rotate-[1.25deg]">
                  <div className="space-y-2 border-b border-line pb-6">
                    <span className="app-kicker text-muted block">
                      FROM RAW FILES TO CLARITY
                    </span>
                    <h3 className="font-serif text-2xl md:text-3xl text-paper">
                      One record. Every claim checked.
                    </h3>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-6 pt-6">
                    <div className="space-y-1.5">
                      <span className="app-kicker text-seal-light block">01</span>
                      <h4 className="font-serif text-lg text-paper">
                        Upload &amp; Lock
                      </h4>
                      <p className="text-xs text-muted leading-relaxed">
                        Calendars, notes, CSVs, and private words to hide
                      </p>
                    </div>
                    <div className="space-y-1.5">
                      <span className="app-kicker text-seal-light block">02</span>
                      <h4 className="font-serif text-lg text-paper">
                        Inspect &amp; Push Back
                      </h4>
                      <p className="text-xs text-muted leading-relaxed">
                        Click [EV-XXX] citations or update AI conclusions
                      </p>
                    </div>
                    <div className="space-y-1.5">
                      <span className="app-kicker text-seal-light block">03</span>
                      <h4 className="font-serif text-lg text-paper">
                        Plan &amp; Share
                      </h4>
                      <p className="text-xs text-muted leading-relaxed">
                        Next year&apos;s guardrails and 0-leak public story
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Band 4: Closing Thesis CTA */}
        <section id="outputs" className="bg-ink py-28 border-b border-line">
          <div className="max-w-3xl mx-auto px-6 text-center space-y-8">
            <span className="app-kicker text-muted block">
              A CLEARER WAY TO LOOK BACK
            </span>
            <h2 className="app-display text-4xl sm:text-5xl md:text-6xl text-paper">
              The record holds the facts.
              <br />
              <span className="italic text-seal-light">The judgement</span> remains
              yours.
            </h2>
            <div className="flex flex-wrap items-center justify-center gap-4 pt-2">
              <Link href="/signup" className="seal-action">
                Create Your Workspace →
              </Link>
              <button
                type="button"
                onClick={handleDemoLogin}
                disabled={demoLoading}
                className="ghost-action"
              >
                {demoLoading ? "Opening Demo..." : "Try Demo Workspace →"}
              </button>
            </div>
          </div>
        </section>
      </main>

      {/* Band 5: Multi-column editorial footer */}
      <footer className="bg-ink text-paper">
        <div className="max-w-[1440px] mx-auto px-6 md:px-12 lg:px-20 py-16">
          <div className="grid grid-cols-1 md:grid-cols-12 gap-12">
            {/* Brand column */}
            <div className="md:col-span-5 space-y-5">
              <Link href="/" className="flex items-center gap-3">
                <span className="w-7 h-7 border border-line bg-ink-raised flex items-center justify-center font-serif text-sm text-seal-light">
                  R
                </span>
                <span className="font-serif text-lg text-paper">
                  Reflections
                </span>
              </Link>
              <p className="text-sm text-muted leading-relaxed max-w-xs">
                Honest annual reflection for individuals and teams—grounded in
                your real calendars, journals, and work logs.
              </p>
              <Link
                href="/signup"
                className="app-kicker text-seal-light hover:text-paper inline-flex items-center gap-1.5 transition-colors"
              >
                <span>Create a Workspace</span>
                <ArrowUpRight className="w-3.5 h-3.5" />
              </Link>
            </div>

            {/* Links columns */}
            <div className="md:col-span-7 grid grid-cols-2 sm:grid-cols-3 gap-8">
              <div className="space-y-3">
                <span className="app-kicker text-muted block">Workspace</span>
                <ul className="space-y-2.5 text-sm text-paper/80">
                  <li>
                    <Link href="/ledger" className="hover:text-paper">
                      01 / My Files
                    </Link>
                  </li>
                  <li>
                    <Link href="/reckoning" className="hover:text-paper">
                      02 / Insights
                    </Link>
                  </li>
                  <li>
                    <Link href="/monograph" className="hover:text-paper">
                      03 / Plan &amp; Story
                    </Link>
                  </li>
                  <li>
                    <Link
                      href="/s/personal-2026-demo"
                      className="hover:text-paper"
                    >
                      Sample Personal Story
                    </Link>
                  </li>
                </ul>
              </div>

              <div className="space-y-3">
                <span className="app-kicker text-muted block">Features</span>
                <ul className="space-y-2.5 text-sm text-paper/80">
                  <li>
                    <a href="#method" className="hover:text-paper">
                      Multi-File Upload
                    </a>
                  </li>
                  <li>
                    <a href="#method" className="hover:text-paper">
                      Low-Data &amp; Quiet Gaps
                    </a>
                  </li>
                  <li>
                    <a href="#privacy" className="hover:text-paper">
                      Two-Layer Privacy Lock
                    </a>
                  </li>
                  <li>
                    <Link
                      href="/s/engineering-team-2026-demo"
                      className="hover:text-paper"
                    >
                      Sample Team Story
                    </Link>
                  </li>
                </ul>
              </div>

              <div className="space-y-3">
                <span className="app-kicker text-muted block">Account</span>
                <ul className="space-y-2.5 text-sm text-paper/80">
                  <li>
                    <Link href="/login" className="hover:text-paper">
                      Sign In
                    </Link>
                  </li>
                  <li>
                    <Link href="/signup" className="hover:text-paper">
                      Create Account
                    </Link>
                  </li>
                  <li>
                    <button
                      type="button"
                      onClick={handleDemoLogin}
                      disabled={demoLoading}
                      className="hover:text-paper cursor-pointer text-left"
                    >
                      Try Demo Workspace
                    </button>
                  </li>
                  <li>
                    <a href="#privacy" className="hover:text-paper">
                      Privacy Guarantee
                    </a>
                  </li>
                </ul>
              </div>
            </div>
          </div>

          <div className="mt-14 pt-6 border-t border-line flex flex-wrap items-center justify-between gap-4">
            <span className="app-kicker text-muted">
              © 2026 Reflections
            </span>
            <span className="app-kicker text-muted">
              Private by design · Honest where data is thin
            </span>
          </div>
        </div>
      </footer>
    </div>
  );
}
