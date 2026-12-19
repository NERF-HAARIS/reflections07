"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { apiFetch, ApiError } from "@/lib/api";
import { AuthUser, useAuthStore } from "@/store/auth";

interface TokenResponse {
  access_token: string;
  user: AuthUser;
}

export default function SignupPage() {
  const router = useRouter();
  const setSession = useAuthStore((s) => s.setSession);

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await apiFetch<TokenResponse>("/api/v1/auth/register", {
        method: "POST",
        body: JSON.stringify({
          full_name: fullName,
          email,
          password,
        }),
        skipAuth: true,
      });
      setSession(res.access_token, res.user);
      router.push("/ledger");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to create account.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-ink text-paper flex flex-col justify-between">
      <header className="border-b border-line">
        <div className="max-w-[1440px] mx-auto px-6 md:px-12 h-[72px] flex items-center justify-between">
          <Link href="/" className="flex items-center gap-3">
            <span className="w-7 h-7 border border-line bg-ink-raised flex items-center justify-center font-serif text-sm text-seal-light">
              R
            </span>
            <span className="font-serif text-lg text-paper">Reflections</span>
          </Link>
          <Link href="/login" className="app-kicker text-muted hover:text-paper">
            Sign In →
          </Link>
        </div>
      </header>

      <main className="flex-1 flex items-center justify-center px-6 py-12">
        <div className="w-full max-w-md product-panel p-8 space-y-6">
          <div className="space-y-3 border-b border-line pb-5">
            <span className="app-kicker text-seal-light block">
              AUTH / CREATE ACCOUNT
            </span>
            <h1 className="app-display text-3xl text-paper">
              Open a fresh <span className="italic text-seal-light">ledger</span>.
            </h1>
            <p className="text-sm text-muted">
              A Personal 2026 workspace will be initialized for your evidence and reflections.
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <label htmlFor="fullName" className="app-kicker text-muted block">
                Full Name
              </label>
              <input
                id="fullName"
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Alex Rivera"
                className="w-full bg-ink-soft border border-line px-3.5 py-2.5 text-sm text-paper placeholder:text-muted/60"
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="email" className="app-kicker text-muted block">
                Email
              </label>
              <input
                id="email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="alex@example.com"
                className="w-full bg-ink-soft border border-line px-3.5 py-2.5 text-sm text-paper placeholder:text-muted/60"
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="password" className="app-kicker text-muted block">
                Password (min 8 chars)
              </label>
              <input
                id="password"
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full bg-ink-soft border border-line px-3.5 py-2.5 text-sm text-paper placeholder:text-muted/60"
              />
            </div>

            {error && (
              <p role="alert" className="border-l-2 border-danger pl-3 text-xs font-mono text-danger">
                {error}
              </p>
            )}

            <button type="submit" disabled={loading} className="seal-action w-full">
              {loading ? "Creating Ledger..." : "Create Account →"}
            </button>
          </form>

          <p className="text-xs text-muted text-center pt-2 border-t border-line">
            Already have an account?{" "}
            <Link href="/login" className="text-seal-light hover:underline">
              Sign in
            </Link>
            .
          </p>
        </div>
      </main>
    </div>
  );
}
