"""Conservative offline extraction that always passes through the verifier."""

from __future__ import annotations

import re

from app.rules import VAGUE_TERMS
from app.schemas import ExtractedItem
from app.verifier import verify_candidates

_PAGE_COUNT = re.compile(r"\b\d+(?:\s+\w+){0,2}\s+pages?\b|\b\d+(?:\s+\w+){0,2}\s+screens?\b", re.I)
_ISO_DATE = re.compile(r"\b20\d{2}-\d{2}-\d{2}\b")
_MONTH_DATE = re.compile(
    r"\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2}(?:st|nd|rd|th)?\b|\b\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\b",
    re.I,
)
_BUDGET = re.compile(
    r"(?:₹\s*\d[\d,]*(?:\.\d{1,2})?(?:\s*[kK])?|Rs\.?\s*\d[\d,]*(?:\.\d{1,2})?(?:\s*[kK])?|INR\s*\d[\d,]*(?:\.\d{1,2})?(?:\s*[kK])?|\$\s*\d[\d,]*(?:\.\d{1,2})?(?:\s*[kK])?)",
    re.I,
)
_DELIVERABLE_PHRASES = (
    "website", "web app", "ecommerce app", "e-commerce app", "ecommerce website", "e-commerce website",
    "landing page", "event registration site", "bakery website", "portfolio site", "portfolio website",
    "consulting firm website", "menu page",
)
_FEATURE_PHRASES = ("online ordering", "admin dashboard", "user login", "contact form", "booking system", "payment integration")
_GATEWAY_PAYMENT = re.compile(r"\b(?:razorpay|stripe|paypal|upi)\s+payments?\b", re.I)


def _item(category: str, title: str, summary: str, status: str, quote: str, start: int, end: int) -> ExtractedItem:
    return ExtractedItem(
        id="pending", category=category, title=title, summary=summary, status=status,
        exact_quote=quote, span_start=start, span_end=end,
        needs_human_review=status != "Confirmed",
        provenance="Client Confirmed" if status == "Confirmed" else "To be confirmed",
    )


def analyze_with_fallback(raw_text: str, reason: str = "Gemini is not configured"):
    """Extract only explicit counts, dates, budgets, and quoted vague wording."""
    vague_matches: list[tuple[int, int, str, str]] = []
    for label, pattern in VAGUE_TERMS:
        for match in pattern.finditer(raw_text):
            vague_matches.append((match.start(), match.end(), match.group(0), label))
    vague_matches.sort(key=lambda row: (row[0], row[1], row[3]))

    candidates: list[ExtractedItem] = []
    seen_vague_spans: set[tuple[int, int]] = set()
    for start, end, quote, label in vague_matches:
        if (start, end) in seen_vague_spans:
            continue
        seen_vague_spans.add((start, end))
        candidates.append(_item(
            "feature", f"Unclear wording: {label}",
            f'The source uses "{quote}" without measurable criteria.',
            "Unclear", quote, start, end,
        ))

    phrase_candidates = []
    for category, phrases in (("deliverable", _DELIVERABLE_PHRASES), ("feature", _FEATURE_PHRASES)):
        for phrase in phrases:
            pattern = re.compile(r"(?<!\w)" + r"\s+".join(map(re.escape, phrase.split())) + r"(?!\w)", re.I)
            phrase_candidates.extend((m.start(), m.end(), category, m.group(0)) for m in pattern.finditer(raw_text))
    phrase_candidates.extend((m.start(), m.end(), "feature", m.group(0)) for m in _GATEWAY_PAYMENT.finditer(raw_text))
    phrase_candidates.sort(key=lambda row: (row[0], -(row[1] - row[0])))
    accepted_spans = []
    for start, end, category, quote in phrase_candidates:
        if any(start < old_end and old_start < end for old_start, old_end in accepted_spans):
            continue
        accepted_spans.append((start, end))
        title = quote[:1].upper() + quote[1:]
        candidates.append(_item(category, title, f"The brief explicitly includes {quote}.",
                                "Confirmed", quote, start, end))

    for match in _PAGE_COUNT.finditer(raw_text):
        quote = match.group(0)
        candidates.append(_item("deliverable", "Explicit page count", f"The brief specifies {quote}.",
                                "Confirmed", quote, match.start(), match.end()))
    for pattern in (_ISO_DATE, _MONTH_DATE):
        for match in pattern.finditer(raw_text):
            quote = match.group(0)
            candidates.append(_item("date", "Explicit calendar date", f"The brief names {quote}.",
                                    "Confirmed", quote, match.start(), match.end()))
    for match in _BUDGET.finditer(raw_text):
        quote = match.group(0)
        candidates.append(_item("constraint", "Explicit budget", f"The brief states a budget of {quote}.",
                                "Confirmed", quote, match.start(), match.end()))

    candidates.sort(key=lambda item: (item.span_start if item.span_start is not None else len(raw_text), item.title))
    candidates = [candidate.model_copy(update={"id": f"item-{i}"}) for i, candidate in enumerate(candidates, 1)]
    return verify_candidates(raw_text, candidates, [], mode="rule_fallback", fallback_reason=reason)
