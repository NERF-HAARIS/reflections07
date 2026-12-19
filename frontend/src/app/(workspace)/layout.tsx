"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { useAuthStore } from "@/store/auth";

interface WorkspaceItem {
  id: string;
  title: string;
  mode: string;
  year: number;
  status: string;
}

const NAV_ITEMS = [
  { href: "/ledger", label: "01 / MY FILES" },
  { href: "/reckoning", label: "02 / INSIGHTS" },
  { href: "/monograph", label: "03 / PLAN & STORY" },
];

export default function WorkspaceLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { token, user, activeWorkspaceId, setActiveWorkspaceId, clearSession } =
    useAuthStore();

  const { data: workspaces } = useQuery<WorkspaceItem[]>({
    queryKey: ["workspaces"],
    queryFn: () => apiFetch<WorkspaceItem[]>("/api/v1/workspaces"),
    enabled: Boolean(token),
  });

  useEffect(() => {
    if (workspaces && workspaces.length > 0) {
      const exists = workspaces.some((w) => w.id === activeWorkspaceId);
      if (!exists) {
        setActiveWorkspaceId(workspaces[0].id);
      }
    }
  }, [workspaces, activeWorkspaceId, setActiveWorkspaceId]);

  const handleSignOut = () => {
    clearSession();
    router.push("/login");
  };

  return (
    <div className="min-h-screen bg-ink text-paper flex flex-col">
      <header className="no-print border-b border-line bg-ink-raised">
        <div className="max-w-[1440px] mx-auto px-6 md:px-12 h-[64px] flex items-center justify-between gap-6">
          <div className="flex items-center gap-8">
            <Link href="/" className="flex items-center gap-2.5">
              <span className="w-6 h-6 border border-line bg-ink-soft flex items-center justify-center font-serif text-xs text-seal-light">
                R
              </span>
              <span className="font-serif text-base text-paper">Reflections</span>
            </Link>

            <nav className="flex items-center gap-1 sm:gap-2">
              {NAV_ITEMS.map((item) => {
                const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`px-3 py-2 app-kicker border-b-2 transition-colors ${
                      active
                        ? "border-seal text-paper"
                        : "border-transparent text-muted hover:text-paper"
                    }`}
                  >
                    {item.label}
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-4">
            {workspaces && workspaces.length > 0 && (
              <select
                aria-label="Active workspace"
                value={activeWorkspaceId ?? workspaces[0].id}
                onChange={(e) => setActiveWorkspaceId(e.target.value)}
                className="bg-ink-soft border border-line px-3 py-1.5 font-mono text-xs text-paper"
              >
                {workspaces.map((ws) => (
                  <option key={ws.id} value={ws.id}>
                    {ws.title} ({ws.mode})
                  </option>
                ))}
              </select>
            )}

            {user && (
              <span className="hidden md:inline font-mono text-xs text-muted">
                {user.email}
              </span>
            )}

            <button
              type="button"
              onClick={handleSignOut}
              className="app-kicker text-muted hover:text-seal-light cursor-pointer"
            >
              Sign Out
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1 w-full max-w-[1440px] mx-auto px-6 md:px-12 py-10">
        {children}
      </main>
    </div>
  );
}
