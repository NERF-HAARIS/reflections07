"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useState } from "react";
import { apiFetch, ApiError } from "@/lib/api";
import { AuthUser, useAuthStore } from "@/store/auth";

interface TokenResponse {
  access_token: string;
  user: AuthUser;
}

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const nextPath = searchParams.get("next") || "/ledger";
  const setSession = useAuthStore((s) => s.setSession);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await apiFetch<TokenResponse>("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
        skipAuth: true,
      });
      setSession(res.access_token, res.user);
      router.push(nextPath);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to sign in.");
    } finally {
      setLoading(false);
    }
  };

  const handleDemo = async () => {
    setError(null);
    setLoading(true);
    try {
      const res = await apiFetch<TokenResponse>("/api/v1/auth/demo", {
        method: "POST",
        skipAuth: true,
      });
      setSession(res.access_token, res.user);
      router.push("/ledger");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Demo workspace unavailable.");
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
          <Link href="/signup" className="app-kicker text-muted hover:text-paper">
            Create Account →
          </Link>
        </div>
      </header>

      <main className="flex-1 flex items-center justify-center px-6 py-12">
        <div className="w-full max-w-md product-panel p-8 space-y-6">
          <div className="space-y-3 border-b border-line pb-5">
            <span className="app-kicker text-seal-light block">
              AUTH / SIGN IN
            </span>
            <h1 className="app-display text-3xl text-paper">
              Return to your <span className="italic text-seal-light">ledger</span>.
            </h1>
            <p className="text-sm text-muted">
              Sign in with your account credentials or open the seeded demo workspace.
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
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
                placeholder="you@example.com"
                className="w-full bg-ink-soft border border-line px-3.5 py-2.5 text-sm text-paper placeholder:text-muted/60"
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="password" className="app-kicker text-muted block">
                Password
              </label>
              <input
                id="password"
                type="password"
                required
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
              {loading ? "Signing In..." : "Sign In →"}
            </button>
          </form>

          <div className="pt-4 border-t border-line space-y-3">
            <button
              type="button"
              onClick={handleDemo}
              disabled={loading}
              className="ghost-action w-full"
            >
              Open Demo Workspace (Personal & Team 2026)
            </button>
            <p className="text-xs text-muted text-center">
              No account yet?{" "}
              <Link href="/signup" className="text-seal-light hover:underline">
                Create one here
              </Link>
              .
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-ink" />}>
      <LoginForm />
    </Suspense>
  );
}
