import re
from dataclasses import dataclass

_WORD_RE = re.compile(r"[A-Za-z0-9]{4,}")


@dataclass
class PrivacyAuditResult:
    excluded_sources: int
    excluded_atoms: int
    redacted_terms_blocked: int
    leaks_detected: int
    flagged_terms: list[str]

    def to_dict(self) -> dict:
        return {
            "excluded_sources": self.excluded_sources,
            "excluded_atoms": self.excluded_atoms,
            "redacted_terms_blocked": self.redacted_terms_blocked,
            "leaks_detected": self.leaks_detected,
            "flagged_terms": self.flagged_terms,
        }


def audit_generated_story(
    markdown_body: str,
    redacted_terms: list[str],
    private_snippets: list[str],
    excluded_sources: int,
    excluded_atoms: int,
) -> tuple[str, PrivacyAuditResult]:
    """Layer 2 Privacy Firewall: scan generated text with pre-compiled regexes for redacted terms and private snippets."""
    flagged: list[str] = []
    sanitized = markdown_body

    compiled_terms = [
        (term.strip(), re.compile(re.escape(term.strip()), re.IGNORECASE))
        for term in redacted_terms
        if term.strip()
    ]

    for clean_term, pattern in compiled_terms:
        if pattern.search(sanitized):
            flagged.append(clean_term)
            sanitized = pattern.sub("[REDACTED]", sanitized)

    for snippet in private_snippets:
        words = _WORD_RE.findall(snippet)
        if len(words) >= 5:
            phrase = " ".join(words[:5])
            phrase_pattern = re.compile(re.escape(phrase), re.IGNORECASE)
            if phrase_pattern.search(sanitized):
                flagged.append("private_excerpt")
                sanitized = phrase_pattern.sub("[PRIVATE CONTEXT REMOVED]", sanitized)

    residual_leaks = sum(1 for _, pattern in compiled_terms if pattern.search(sanitized))

    audit = PrivacyAuditResult(
        excluded_sources=excluded_sources,
        excluded_atoms=excluded_atoms,
        redacted_terms_blocked=len(compiled_terms),
        leaks_detected=residual_leaks,
        flagged_terms=flagged,
    )
    return sanitized, audit
