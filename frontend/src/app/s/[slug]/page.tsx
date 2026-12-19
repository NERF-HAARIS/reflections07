import Link from "next/link";
import { API_BASE_URL } from "@/lib/api";

interface PublicStory {
  slug: string;
  audience: string;
  title: string;
  markdown_body: string;
  privacy_audit: {
    excluded_sources?: number;
    excluded_atoms?: number;
    redacted_terms_blocked?: number;
    leaks_detected?: number;
  };
}

async function fetchPublicStory(slug: string): Promise<PublicStory | null> {
  try {
    const res = await fetch(
      `${API_BASE_URL}/api/v1/public/stories/${encodeURIComponent(slug)}`,
      { cache: "no-store" }
    );
    if (!res.ok) return null;
    return (await res.json()) as PublicStory;
  } catch {
    return null;
  }
}

export default async function PublicSharePage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const story = await fetchPublicStory(slug);

  return (
    <div className="min-h-screen bg-vellum text-ink py-16 px-6">
      <article className="max-w-2xl mx-auto space-y-10">
        <header className="border-b border-ink/15 pb-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <span className="app-kicker text-seal-deep">
              REFLECTIONS · {story ? `${story.audience.replace("_", " ")} STORY` : "YEAR-IN-REVIEW STORY"}
            </span>
            <span className="app-kicker text-ink/70 border border-ink/20 px-2.5 py-1">
              {story?.privacy_audit
                ? `${story.privacy_audit.excluded_atoms ?? 0} PRIVATE HIDDEN · ${story.privacy_audit.leaks_detected ?? 0} LEAKS`
                : "PRIVACY VERIFIED"}
            </span>
          </div>

          <h1 className="app-display text-4xl md:text-5xl text-ink">
            {story ? story.title : "Story not published yet"}
          </h1>
        </header>

        {story ? (
          <div className="space-y-6 font-serif text-lg md:text-[19px] leading-[1.78] text-ink/90">
            {story.markdown_body.split(/\n\s*\n/).map((para, i) => (
              <p key={i}>{para.trim()}</p>
            ))}
          </div>
        ) : (
          <p className="font-serif text-lg text-ink/70">
            No published monograph was found for slug <span className="font-mono text-sm">{slug}</span>.
          </p>
        )}

        <footer className="pt-8 border-t border-ink/15 flex items-center justify-between gap-4">
          <span className="app-kicker text-ink/55">
            GROUNDED IN THE RECORD · ZERO PRIVATE DATA EXPOSED
          </span>
          <Link href="/" className="app-kicker text-seal-deep hover:underline">
            Reflections →
          </Link>
        </footer>
      </article>
    </div>
  );
}
