"""Conservative offline extraction that always passes through the verifier."""

from __future__ import annotations

import re

from app.rules import VAGUE_TERMS, find_count_hedges, is_negated_match
from app.schemas import ExtractedItem
from app.verifier import verify_candidates

_PAGE_COUNT = re.compile(r"\b\d+(?:[\s-]+\w+){0,2}[\s-]+pages?\b|\b\d+(?:[\s-]+\w+){0,2}[\s-]+screens?\b", re.I)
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
    "landing page", "event registration site", "bakery website", "static portfolio", "portfolio site", "portfolio website",
    "consulting firm website", "menu page",
)
_FEATURE_PHRASES = ("online ordering", "admin dashboard", "user login", "contact form", "booking system", "payment integration")
_GATEWAY_PAYMENT = re.compile(r"\b(?:razorpay|stripe|paypal|square|upi)\s+payments?\b", re.I)
_RESPONSIBILITY_PATTERNS = (
    (
        "Content and asset ownership",
        re.compile(
            r"\b(?:the\s+)?(?:client|we|team|you)\s+(?:will\s+|to\s+|is\s+to\s+|are\s+to\s+)?"
            r"(?:supply|supplies|provide|provides|deliver|delivers|send|sends|own|owns|(?:is|are)\s+responsible\s+for)\s+"
            r"(?:all\s+)?(?:the\s+)?(?:content|copy|text|images?|photos?|logos?|branding|brand\s+assets?)"
            r"(?:(?:\s*,\s*|\s+and\s+)(?:all\s+)?(?:the\s+)?(?:content|copy|text|images?|photos?|logos?|branding|brand\s+assets?))*",
            re.I,
        ),
    ),
    (
        "Content and asset ownership",
        re.compile(
            r"\b(?:all\s+)?(?:content|copy|text|images?|photos?|logos?|branding|brand\s+assets?)"
            r"(?:(?:\s*,\s*|\s+and\s+)(?:content|copy|text|images?|photos?|logos?|branding|brand\s+assets?))*\s+"
            r"(?:will\s+be\s+|are\s+|is\s+)?(?:supplied|provided|delivered|sent|owned)\s+by\s+(?:the\s+)?(?:client|us|you|our\s+team)\b",
            re.I,
        ),
    ),
    (
        "Deployment and launch handoff",
        re.compile(
            r"\b(?:deploys?|deployed|deploying|host(?:ed|ing)?)\s+(?:to|on|via)\s+(?:the\s+)?(?:client(?:'s|s)?\s+)?"
            r"(?:[A-Za-z0-9._-]+\s+){0,2}(?:account|vercel|netlify|cloudflare|aws|github|hosting|server)\b",
            re.I,
        ),
    ),
    (
        "Deployment and launch handoff",
        re.compile(
            r"\bclient\s+owns?\s+(?:the\s+)?(?:domain|hosting)(?:\s+and\s+(?:the\s+)?(?:domain|hosting))?\b"
            r"|\b(?:domain|hosting)(?:\s+and\s+(?:domain|hosting))?\s+(?:is|are)?\s*owned\s+by\s+(?:the\s+)?client\b"
            r"|\b(?:launch\s+)?hand[- ]?off(?:\s+(?:to|via)\s+(?:the\s+)?[A-Za-z0-9._-]+(?:\s+[A-Za-z0-9._-]+){0,3})?\b",
            re.I,
        ),
    ),
    (
        "Definition of done",
        re.compile(
            r"\b(?:definition\s+of\s+done|acceptance\s+criteria|completion\s+criteria)"
            r"(?:\s*(?:is|are|:|-)\s*[^.;?\n]+|\s+(?:agreed|confirmed|signed off))\b"
            r"|\bdone\s+(?:when|means)\s+[^.;?\n]+\b",
            re.I,
        ),
    ),
)


def _item(category: str, title: str, summary: str, status: str, quote: str, start: int, end: int) -> ExtractedItem:
    return ExtractedItem(
        id="pending", category=category, title=title, summary=summary, status=status,
        exact_quote=quote, span_start=start, span_end=end,
        needs_human_review=status != "Confirmed",
        provenance="Client Confirmed" if status == "Confirmed" else "To be confirmed",
    )


def _clean_span(raw_text: str, start: int, end: int) -> tuple[str, int]:
    """Drop sentence punctuation from an extracted quote while preserving source offsets."""
    while end > start and raw_text[end - 1] in ",.;:":
        end -= 1
    return raw_text[start:end], end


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
            phrase_candidates.extend(
                (m.start(), m.end(), category, m.group(0))
                for m in pattern.finditer(raw_text) if not is_negated_match(raw_text, m)
            )
    phrase_candidates.extend(
        (m.start(), m.end(), "feature", m.group(0))
        for m in _GATEWAY_PAYMENT.finditer(raw_text) if not is_negated_match(raw_text, m)
    )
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
        quote, end = _clean_span(raw_text, match.start(), match.end())
        nearby = raw_text[max(0, match.start() - 25):min(len(raw_text), match.end() + 25)]
        hedges = find_count_hedges(nearby)
        candidate = _item(
            "deliverable", "Explicit page count", f"The brief specifies {quote}.",
            "Unclear" if hedges else "Confirmed", quote, match.start(), end,
        )
        if hedges:
            candidate = candidate.model_copy(update={
                "verification_notes": [f"Vagueness Override: flagged ambiguous count qualifier(s): {', '.join(hedges)}"],
            })
        candidates.append(candidate)
    for pattern in (_ISO_DATE, _MONTH_DATE):
        for match in pattern.finditer(raw_text):
            quote, end = _clean_span(raw_text, match.start(), match.end())
            candidates.append(_item("date", "Explicit calendar date", f"The brief names {quote}.",
                                    "Confirmed", quote, match.start(), end))
    for match in _BUDGET.finditer(raw_text):
        quote, end = _clean_span(raw_text, match.start(), match.end())
        candidates.append(_item("constraint", "Explicit budget", f"The brief states a budget of {quote}.",
                                "Confirmed", quote, match.start(), end))

    responsibility_candidates = []
    for title, pattern in _RESPONSIBILITY_PATTERNS:
        for match in pattern.finditer(raw_text):
            responsibility_candidates.append((match.start(), match.end(), title, match.group(0)))
    responsibility_candidates.sort(key=lambda row: (row[0], -(row[1] - row[0])))
    accepted_responsibility_spans: list[tuple[int, int]] = []
    for start, end, title, quote in responsibility_candidates:
        if any(start < old_end and old_start < end for old_start, old_end in accepted_responsibility_spans):
            continue
        accepted_responsibility_spans.append((start, end))
        candidates.append(_item("responsibility", title, f"The brief specifies {quote}.",
                                "Confirmed", quote, start, end))

    candidates.sort(key=lambda item: (item.span_start if item.span_start is not None else len(raw_text), item.title))
    candidates = [candidate.model_copy(update={"id": f"item-{i}"}) for i, candidate in enumerate(candidates, 1)]
    return verify_candidates(raw_text, candidates, [], mode="rule_fallback", fallback_reason=reason)
