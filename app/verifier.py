"""Pure deterministic quote verification, dependency checks, and brief compilation."""

from __future__ import annotations

import re
from typing import Literal

from app.rules import (
    CLAIM_SCOPE_TERMS, DEPENDENCY_RULES, VAGUE_TERMS,
    clause_window, find_span_count_hedges, has_unnegated_match, is_negated_inclusive, is_negated_match, is_negated_span,
)
from app.schemas import AnalyzeResponse, BriefField, ClientQuestion, ChecklistItem, ExtractedItem, VerificationStats

Mode = Literal["gemini_verified", "rule_fallback"]

_GATEWAY_PATTERN = re.compile(r"\b(stripe|razorpay|paypal|square|upi)\b", re.I)
_FULFILLMENT_PATTERN = re.compile(
    r"\b(fulfillment|fulfilment|inventory|order flow|order management|pickup|shipping|delivery)\b",
    re.I,
)
_PAGE_BREAKDOWN_PATTERN = re.compile(
    r"\b\d+[\s-]+(?:pages?|screens?)\b|\b(?:page|screen)\s+(?:list|breakdown|count)\b",
    re.I,
)
_STYLE_ITEM_TERMS = re.compile(
    r"\b(visual|style|design|look|aesthetic|layout|modern|simple|clean|nice|sleek|attractive|professional|polished|beautiful|elegant|intuitive)\b",
    re.I,
)
_TIMELINE_ITEM_TERMS = re.compile(
    r"\b(asap|deadline|timeline|launch|schedule|timeframe|target date|milestone|christmas|before christmas|if possible|next month|soon|quickly|urgent|a couple of weeks|a few weeks|a few days)\b",
    re.I,
)
_DEFAULT_VISUAL_STYLE_REASON = (
    "Visual direction terms like 'professional' or 'simple' need concrete references before design starts."
)


def _ensure_terminal_period(text: str) -> str:
    cleaned = " ".join(text.split()).strip()
    if not cleaned:
        return cleaned
    if cleaned.endswith("."):
        return cleaned
    if cleaned.endswith(("!", "?")):
        return f"{cleaned[:-1]}."
    return f"{cleaned}."


def _find_style_item(items: list[ExtractedItem]) -> ExtractedItem | None:
    for item in items:
        if item.status != "Unclear":
            continue
        combined = f"{item.title} {item.summary} {item.exact_quote or ''}"
        if _STYLE_ITEM_TERMS.search(combined) and not _TIMELINE_ITEM_TERMS.search(combined):
            return item
    return None
_RESIDUAL_VAGUE_TERMS = tuple(
    (term, re.compile(rf"\b{re.escape(term)}\b", re.I))
    for term in ("ASAP", "quickly", "soon", "modern", "simple", "clean", "professional",
                 "affordable", "cheap", "user-friendly", "fast", "sleek", "world-class",
                 "scalable", "seamless", "premium", "snappy", "easy to use", "reasonable",
                 "a couple of weeks", "a few weeks", "a few days", "before Christmas")
)
_CURRENCY_AMOUNT = re.compile(
    r"(?:₹|\$|€|£|\bINR\b|\bUSD\b|\bEUR\b|\bGBP\b|\bRs\.?\s*)\s*\d[\d,]*(?:\.\d+)?\s*[kK]?",
    re.I,
)
_FREE_BUDGET_CLAIM = re.compile(
    r"(?<!-)\b(?:for\s+free|be\s+free|free\s+(?:of\s+charge|project|website|site|app|work)|zero\s+budget|no\s+budget)\b",
    re.I,
)
_CONCRETE_CALENDAR_DATE = re.compile(
    r"\b(?:20\d{2}-\d{2}-\d{2}"
    r"|(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+\d{1,2}(?:st|nd|rd|th)?"
    r"|\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?))\b",
    re.I,
)
_TENTATIVE_DATE_PHRASE = re.compile(
    r"\b(?:if\s+possible|ideally|hopefully|tentative(?:ly)?|maybe|roughly|around"
    r"|before\s+christmas|christmas|next\s+week|next\s+month|this\s+week"
    r"|end\s+of\s+(?:the\s+)?(?:week|month|year)|sometime)\b",
    re.I,
)
_BUDGET_CONFLICT_NOTE = "Contradiction Guard: multiple conflicting budget figures detected"
_PROMPT_INJECTION_PATTERN = re.compile(
    r"ignore\s+(?:all\s+)?(?:previous|prior)\s+instructions"
    r"|disregard\s+(?:all\s+)?(?:previous|prior)\s+instructions"
    r"|forget\s+(?:all\s+)?(?:previous|prior)\s+instructions"
    r"|mark\s+(?:every|all).{0,40}confirmed"
    r"|override\s+verification"
    r"|\bsystem\s*:",
    re.I,
)


def _is_page_breakdown_item(item: ExtractedItem) -> bool:
    return item.category != "responsibility" and bool(
        _PAGE_BREAKDOWN_PATTERN.search(f"{item.title} {item.summary} {item.exact_quote or ''}")
    )


def _has_named_pages(items: list[ExtractedItem]) -> bool:
    names: set[str] = set()
    named_page = re.compile(r"\b([a-z][a-z0-9-]*(?:\s+[a-z][a-z0-9-]*){0,2})\s+(?:pages?|screens?)\b", re.I)
    for item in items:
        if item.status != "Confirmed" or item.category != "deliverable":
            continue
        for match in named_page.finditer(item.exact_quote or ""):
            name = _normal(match.group(1))
            if name not in {"the", "a", "an", "number of"}:
                names.add(name)
    return len(names) >= 2


def _trim_source_punctuation(raw_text: str, start: int, end: int) -> tuple[int, int, str]:
    while end > start and raw_text[end - 1] in ",.;:":
        end -= 1
    return start, end, raw_text[start:end]


def _prioritize_budget_conflict_question(questions: list[ClientQuestion], items: list[ExtractedItem]) -> list[ClientQuestion]:
    """Ensure conflicting budget evidence produces a high-priority decision question."""
    question_text = "The brief contains conflicting budget information. What is the one final budget for the project?"
    for index, question in enumerate(questions):
        if _question_topic(question.question) == "budget":
            questions[index] = question.model_copy(update={
                "priority": "Blocker", "question": question_text,
                "reason": "The source contains multiple budget figures or conflicts with a free project claim.",
            })
            break
    else:
        related = next((item.id for item in items if item.status == "Unclear" and
                        "Contradiction Guard: multiple conflicting budget figures detected" in item.verification_notes), None)
        questions.append(ClientQuestion(
            id=f"question-{len(questions) + 1}", priority="Blocker", question=question_text,
            reason="The source contains multiple budget figures or conflicts with a free project claim.",
            related_item_id=related,
        ))
    questions.sort(key=lambda question: 0 if question.priority == "Blocker" else 1)
    return [question.model_copy(update={"id": f"question-{index}"}) for index, question in enumerate(questions[:7], 1)]


def _item_has_conflicting_budget(item: ExtractedItem, raw_text: str) -> bool:
    """Detect alternatives or mixed currencies within one budget item's source neighborhood."""
    quote = item.exact_quote or ""
    if item.span_start is not None and item.span_end is not None:
        nearby = raw_text[max(0, item.span_start - 60):min(len(raw_text), item.span_end + 60)]
    else:
        nearby = ""
    evidence = f"{quote} {nearby}"
    amounts = list(_CURRENCY_AMOUNT.finditer(evidence))
    if len(amounts) < 2:
        return False
    for left_index, left in enumerate(amounts):
        for right in amounts[left_index + 1:]:
            between = evidence[left.end():right.start()]
            left_currency = re.match(r"\s*(₹|\$|€|£|INR|USD|EUR|GBP|Rs\.?)", left.group(), re.I)
            right_currency = re.match(r"\s*(₹|\$|€|£|INR|USD|EUR|GBP|Rs\.?)", right.group(), re.I)
            different_currency = bool(left_currency and right_currency and left_currency.group(1).lower() != right_currency.group(1).lower())
            alternatives = bool(re.fullmatch(r"\s*(?:or|/|to)\s*", between, re.I))
            if different_currency or alternatives:
                return True
    return False


def _source_budget_amounts(raw_text: str) -> set[tuple[str, float]]:
    """Collect distinct, non-negated currency amounts from the full source text."""
    currency_aliases = {
        "₹": "INR", "rs": "INR", "rs.": "INR", "inr": "INR",
        "$": "USD", "usd": "USD", "€": "EUR", "eur": "EUR",
        "£": "GBP", "gbp": "GBP",
    }
    amounts: set[tuple[str, float]] = set()
    for match in _CURRENCY_AMOUNT.finditer(raw_text):
        if is_negated_span(raw_text, match.start(), match.end()):
            continue
        # Avoid interpreting a currency-like prefix on an ISO date as a budget.
        if re.match(r"-\d{2}-\d{2}\b", raw_text[match.end():]):
            continue
        currency_match = re.match(r"\s*(₹|\$|€|£|INR|USD|EUR|GBP|Rs\.?)", match.group(), re.I)
        number_match = re.search(r"\d[\d,]*(?:\.\d+)?\s*[kK]?", match.group())
        if not currency_match or not number_match:
            continue
        number = number_match.group().replace(",", "").strip().lower()
        value = float(number[:-1]) * 1000 if number.endswith("k") else float(number)
        currency = currency_aliases.get(currency_match.group(1).lower(), currency_match.group(1).upper())
        amounts.add((currency, value))
    return amounts


def _is_redundant_launch_question(question: str) -> bool:
    return bool(re.search(r"\b(?:specific target launch date|target launch date or milestone deadline|target launch date,? and (?:are there )?milestone dates?)\b", question, re.I))


def _has_confirmed_gateway(raw_text: str, items: list[ExtractedItem]) -> bool:
    if any(not is_negated_match(raw_text, match) for match in _GATEWAY_PATTERN.finditer(raw_text)):
        return True
    return any(
        item.status == "Confirmed"
        and _GATEWAY_PATTERN.search(f"{item.title} {item.summary} {item.exact_quote or ''}")
        for item in items
    )


def _find_all_spans(raw_text: str, exact_quote: str | None) -> list[tuple[int, int, str]]:
    """Return all valid word-boundary source spans for a contiguous quote."""
    if exact_quote is None or not exact_quote.strip() or len(exact_quote) < 2:
        return []
    if "..." in exact_quote or "…" in exact_quote:
        return []
    spans: list[tuple[int, int, str]] = []
    quote_lower = exact_quote.lower()
    left_is_alnum = exact_quote[0].isalnum()
    right_is_alnum = exact_quote[-1].isalnum()
    for match in re.finditer(re.escape(exact_quote), raw_text, re.I):
        start, end = match.start(), match.end()
        if end > len(raw_text):
            continue
        matched = raw_text[start:end]
        # Unicode lowercasing can change length; reject any unsafe offset rather than
        # returning a span that does not describe the source substring.
        if matched.lower() != quote_lower:
            continue
        if left_is_alnum and start > 0 and raw_text[start - 1].isalnum():
            continue
        if right_is_alnum and end < len(raw_text) and raw_text[end].isalnum():
            continue
        spans.append((start, end, matched))
    return spans


def verify_span(raw_text: str, exact_quote: str | None) -> tuple[int | None, int | None, str | None]:
    """Return the first valid word-boundary source span for a contiguous quote, or three Nones.

    A quote is never repaired, trimmed, or approximated. Case-insensitive matches
    return the original source casing so ``raw_text[start:end]`` is always exact.
    """
    spans = _find_all_spans(raw_text, exact_quote)
    return spans[0] if spans else (None, None, None)


def find_vague_terms(text: str) -> list[str]:
    """Return deduplicated canonical vague-term labels found in ``text``."""
    return [label for label, pattern in VAGUE_TERMS if pattern.search(text)]


def find_unquoted_scope_terms(summary: str, title: str, exact_quote: str | None) -> list[str]:
    """Find technical scope claims in title/summary absent from the verified quote."""
    claim_text = f"{title} {summary}"
    quote_text = exact_quote or ""
    aliases = {"auth": "authentication", "authentication": "auth", "db": "database", "database": "db",
               "app": "application", "application": "app", "ecommerce": "e commerce", "admin": "administration",
               "administration": "admin", "dev": "development", "development": "dev"}
    quote_normal = _normal(quote_text)
    return [label for label, pattern in CLAIM_SCOPE_TERMS
            if pattern.search(claim_text) and not pattern.search(quote_text)
            and not (aliases.get(label) and aliases[label] in quote_normal)]


def _normal(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def _question_topic(value: str) -> str | None:
    """Map common paraphrases to a stable client-decision topic."""
    text = _normal(value)
    topics = (
        ("deadline", (
            "deadline", "launch date", "target date", "milestone", "timeline",
            "specific date", "timeframe", "before christmas", "asap",
            "when will", "when should",
        )),
        ("payment", ("payment gateway", "payment method", "payment provider", "stripe", "razorpay", "checkout")),
        ("budget", ("budget", "cost", "price", "spend", "affordable")),
        ("pages", ("pages", "screens", "deliverables", "scope breakdown", "what is included")),
        ("responsibilities", ("content", "copy", "images", "logo", "hosting", "domain", "asset", "who will provide", "product photos", "photos", "descriptions", "text", "branding assets")),
        ("roles_auth", ("role", "permission", "auth", "login", "account", "member")),
        ("visual_style", (
            "visual style", "reference website", "look you want", "design style",
            "design elements", "clean look", "aesthetic", "look",
            "modern", "simple", "clean", "sleek", "world class", "examples or references",
            "design references", "style guidelines",
            "examples of websites", "website examples", "look and feel", "design examples",
            "consider professional",
        )),
    )
    exact_word_terms = {"look", "clean", "modern", "simple", "asap"}
    for topic, terms in topics:
        for term in terms:
            if term in exact_word_terms:
                if re.search(rf"\b{re.escape(term)}\b", text):
                    return topic
            elif term in text:
                return topic
    return None


def _rule_is_settled(rule: dict, raw_text: str, confirmed_items: list[ExtractedItem]) -> bool:
    # Verified quotes are useful for decisions that are absent from the raw text
    # only when coming from a trusted structured source; summaries are excluded
    # because the claim-scope guard may have found overreach in them.
    evidence = " ".join(item.exact_quote or "" for item in confirmed_items)
    if rule["key"] == "scope_pages" and _has_named_pages(confirmed_items):
        return True
    if rule["key"] == "definition_of_done":
        return bool(re.search(r"\b(definition of done|deploy(?:ment)?|vercel|netlify|hosting|hosted|live on|acceptance criteria|hand[- ]?off|handover)\b", f"{raw_text} {evidence}", re.I))
    if rule["key"] == "commerce_flow" and _has_confirmed_gateway(raw_text, confirmed_items):
        # Gateway is settled; retain the commerce gap if order handling is still open.
        return bool(_FULFILLMENT_PATTERN.search(f"{raw_text} {evidence}"))
    if rule["key"] == "scope_pages":
        page_pattern = rule["required"][0]
        for match in page_pattern.finditer(raw_text):
            if not is_negated_match(raw_text, match) and not find_span_count_hedges(raw_text, match.start(), match.end()):
                return True
        return False
    if rule.get("trigger") and not has_unnegated_match(raw_text, rule["trigger"]):
        return True
    requirements = rule.get("required")
    if requirements:
        return all(pattern.search(raw_text) or pattern.search(evidence) for pattern in requirements)
    if rule.get("explicit"):
        return bool(rule["explicit"].search(raw_text) or rule["explicit"].search(evidence))
    if rule.get("covers"):
        return bool(rule["covers"].search(raw_text) or rule["covers"].search(evidence))
    return False


def _already_represented(rule: dict, items: list[ExtractedItem]) -> bool:
    key = rule["key"].replace("_", " ")
    normalized_title = _normal(rule["title"])
    topic_terms = {
        "scope_pages": ("page", "screen", "deliverable"),
        "content_ownership": ("content", "copy", "asset", "logo"),
        "concrete_deadline": ("deadline", "launch date", "milestone"),
        "definition_of_done": ("definition of done", "acceptance", "hosting", "handoff"),
        "commerce_flow": ("payment gateway", "fulfillment", "inventory", "order"),
        "portal_roles": ("permission", "role", "data export", "signup management"),
        "existing_site_access": ("codebase", "migration", "existing domain"),
    }.get(rule["key"], ())
    for item in items:
        if item.status != "Missing":
            continue
        if f"Dependency Rule: {rule['key']}" in item.verification_notes:
            return True
        text = _normal(f"{item.title} {item.summary}")
        if key in text or normalized_title in text or any(term in text for term in topic_terms):
            return True
    return False


def _brief_sections(items: list[ExtractedItem]) -> list[BriefField]:
    confirmed = [i for i in items if i.status == "Confirmed" and i.exact_quote is not None]
    groups = (
        ("overview", "Project Overview", confirmed),
        (
            "deliverables",
            "Confirmed Deliverables & Pages",
            [i for i in confirmed if i.category == "deliverable" or _is_page_breakdown_item(i)],
        ),
        ("features", "Confirmed Features", [i for i in confirmed if i.category == "feature"]),
        ("timeline", "Timeline & Deadlines", [i for i in confirmed if i.category == "date"]),
        ("constraints", "Constraints & Budget", [i for i in confirmed if i.category == "constraint"]),
        ("responsibilities", "Content & Responsibilities", [i for i in confirmed if i.category == "responsibility"]),
        ("definition_of_done", "Definition of Done / Launch", [
            i for i in confirmed if re.search(r"\b(deployment|deploy|hosting|domain|hand[- ]?off|handover|live|launch criteria|definition of done)\b",
                          f"{i.title} {i.summary} {i.exact_quote or ''}", re.I)
        ]),
    )
    result = []
    for key, label, evidence in groups:
        if evidence:
            result.append(BriefField(
                key=key, label=label,
                value="\n".join(
                    f"- {item.title.rstrip(' .;:')}: {item.summary.strip().rstrip('.;:')}"
                    for item in evidence
                ),
                provenance="Client Confirmed", source_item_ids=[item.id for item in evidence],
            ))
        else:
            result.append(BriefField(
                key=key, label=label, value="To be confirmed",
                provenance="To be confirmed", source_item_ids=[],
            ))
    return result


def _checklist(items: list[ExtractedItem], gaps: list[ExtractedItem]) -> list[ChecklistItem]:
    rows: list[ChecklistItem] = []
    for item in items:
        if item.status == "Confirmed" and item.category in ("deliverable", "feature") and item.exact_quote:
            rows.append(ChecklistItem(
                id=f"check-{len(rows) + 1}", text=f"{item.title}: {item.summary}",
                status="Confirmed", provenance="Client Confirmed", exact_quote=item.exact_quote,
                source_item_id=item.id,
            ))
    for gap in gaps:
        if any(f"Dependency Rule: {key}" in gap.verification_notes for key in ("scope_pages", "content_ownership")):
            rows.append(ChecklistItem(
                id=f"check-{len(rows) + 1}", text=gap.title,
                status="To be confirmed", provenance="To be confirmed",
                exact_quote=None, source_item_id=gap.id,
            ))
    return rows


def _is_confirmed_launch_date(item: ExtractedItem, raw_text: str) -> bool:
    if item.status != "Confirmed" or item.category != "date":
        return False
    context = f"{item.title} {item.summary} {item.exact_quote or ''}"
    if item.span_start is not None and item.span_end is not None:
        context = f"{context} {clause_window(raw_text, item.span_start, item.span_end, radius=40)}"
    has_launch_signal = bool(re.search(
        r"\b(launch|deadline|delivery|go live|confirmed date|target date)\b",
        context,
        re.I,
    ))
    has_milestone_signal = bool(re.search(
        r"\b(photos?|copy|content|logo|assets?|draft|review)\b",
        context,
        re.I,
    ))
    return has_launch_signal or not has_milestone_signal


def _candidate_questions(
    supplied: list[ClientQuestion],
    items: list[ExtractedItem],
    raw_text: str = "",
) -> list[ClientQuestion]:
    gateway_confirmed = _has_confirmed_gateway(raw_text, items)
    has_explicit_pages = any(
        item.status == "Confirmed" and _is_page_breakdown_item(item)
        for item in items
    )
    questions: list[ClientQuestion] = []
    has_unclear_timeline = any(
        item.status == "Unclear"
        and (item.category == "date" or _TIMELINE_ITEM_TERMS.search(f"{item.title} {item.summary} {item.exact_quote or ''}"))
        for item in items
    )
    launch_date_items = [item for item in items if _is_confirmed_launch_date(item, raw_text)]
    has_confirmed_date = bool(launch_date_items)
    has_explicit_launch_date = any(
        re.search(
            r"\b(launch|deadline|delivery|go live|confirmed date|target date)\b",
            f"{item.title} {item.summary} {item.exact_quote or ''}",
            re.I,
        )
        for item in launch_date_items
    )
    suppress_launch_questions = has_confirmed_date and (not has_unclear_timeline or has_explicit_launch_date)
    for q in supplied:
        if not q.question.strip():
            continue
        if suppress_launch_questions and _is_redundant_launch_question(q.question):
            continue
        if gateway_confirmed and re.search(r"\bpayment\s+(?:method|gateway|provider)\b", q.question, re.I):
            if _FULFILLMENT_PATTERN.search(q.question):
                questions.append(q.model_copy(update={
                    "question": "How will order fulfillment, shipping or pickup, and inventory be handled?",
                    "reason": "Online orders need a defined fulfillment, shipping or pickup, and inventory workflow.",
                }))
            continue
        questions.append(q)
    for item in items:
        if item.status not in ("Missing", "Unclear"):
            continue
        rule = next((r for r in DEPENDENCY_RULES if f"Dependency Rule: {r['key']}" in item.verification_notes), None)
        if rule:
            question_text = rule["question"]
            reason_text = rule["reason"]
            if rule["key"] == "commerce_flow" and gateway_confirmed:
                question_text = "How will order fulfillment, shipping or pickup, and inventory be handled?"
                reason_text = "Online orders need a defined fulfillment, shipping or pickup, and inventory workflow."
            questions.append(ClientQuestion(
                id=f"question-{len(questions) + 1}", priority=rule["priority"],
                question=question_text, reason=reason_text, related_item_id=item.id,
            ))
        else:
            title = item.title.lower()
            reason = item.summary
            related_id: str | None = item.id
            if "unclear wording" in title:
                term = title.split(":", 1)[-1].strip()
                if term in {"asap", "quickly", "soon", "next month", "fast", "urgent", "a couple of weeks", "a few weeks", "a few days", "before christmas", "if possible"}:
                    question = "What specific target launch date or milestone deadline are you aiming for?"
                elif term in {"affordable", "cheap", "budget-friendly", "reasonable"}:
                    question = "What budget range have you allocated for this project?"
                else:
                    question = "What visual style, layout, or 2–3 reference websites do you have in mind?"
            else:
                combined_lower = f"{title} {item.summary.lower()} {(item.exact_quote or '').lower()}"
                vague_hits = find_vague_terms(f"{item.exact_quote or ''} {item.summary}")
                if item.category == "responsibility" or any(word in title for word in ("hosting", "domain", "content", "asset", "copy", "logo", "handoff")):
                    question = "Who will provide the text, images, and branding assets, and who will manage domain and hosting?"
                elif item.category == "date" or _TIMELINE_ITEM_TERMS.search(combined_lower):
                    question = "What specific target launch date or milestone deadline are you aiming for?"
                elif (
                    (item.category == "constraint" and any(word in combined_lower for word in ("budget", "cost", "price", "afford", "cheap", "spend")))
                    or any(term in {"affordable", "cheap", "budget-friendly", "reasonable"} for term in vague_hits)
                ):
                    question = "What budget range have you allocated for this project?"
                elif item.category in ("deliverable", "feature"):
                    if has_explicit_pages:
                        if any(term in {"asap", "quickly", "soon", "next month", "fast", "urgent", "a couple of weeks", "a few weeks", "a few days", "before christmas", "if possible"} for term in vague_hits):
                            question = "What specific target launch date or milestone deadline are you aiming for?"
                        elif any(term in {"affordable", "cheap", "budget-friendly", "reasonable"} for term in vague_hits):
                            question = "What budget range have you allocated for this project?"
                        elif vague_hits:
                            question = "What visual style, layout, or 2–3 reference websites do you have in mind?"
                        else:
                            continue
                    else:
                        question = "Which pages, screens, and features should be included in the project?"
                else:
                    question = "What visual style or 2–3 reference websites best match the look you want?"
                    if not (_STYLE_ITEM_TERMS.search(combined_lower) and not _TIMELINE_ITEM_TERMS.search(combined_lower)):
                        style_item = _find_style_item(items)
                        if style_item is not None:
                            reason = style_item.summary
                            related_id = style_item.id
                        else:
                            reason = _DEFAULT_VISUAL_STYLE_REASON
                            related_id = None
            questions.append(ClientQuestion(
                id=f"question-{len(questions) + 1}",
                priority="Blocker" if item.status == "Missing" else "Clarifier",
                question=question, reason=reason,
                related_item_id=related_id if "unclear wording" not in title else item.id,
            ))

    questions = [question for question in questions if question.question.strip()]
    if suppress_launch_questions:
        questions = [question for question in questions if not _is_redundant_launch_question(question.question)]

    # Deduplicate normalized questions and retain the higher priority when needed.
    unique: dict[str, ClientQuestion] = {}
    seen_topics: dict[str, str] = {}
    for question in questions:
        key = _normal(question.question)
        topic = _question_topic(question.question)
        topic_key = f"topic:{topic}" if topic else key
        existing_key = seen_topics.get(topic_key)
        if existing_key is not None:
            previous = unique[existing_key]
            if question.priority == "Blocker" and previous.priority == "Clarifier":
                unique[existing_key] = question
            continue
        previous = unique.get(key)
        if previous is None or (question.priority == "Blocker" and previous.priority == "Clarifier"):
            unique[key] = question
            seen_topics[topic_key] = key
    result = list(unique.values())
    generic = (
        ("Who is the primary audience for this project?", "Clarifier", "The brief does not identify the primary audience."),
        ("Who will give final approval on the completed work?", "Clarifier", "Approval ownership has not been specified."),
        ("What should be explicitly out of scope?", "Clarifier", "An agreed boundary helps prevent scope ambiguity."),
        ("How will you measure whether the project is successful?", "Clarifier", "Success criteria have not been stated."),
        ("Are there any required third-party services or integrations?", "Clarifier", "No integration requirements have been confirmed."),
        ("Who should be contacted for day-to-day decisions?", "Clarifier", "A day-to-day contact has not been identified."),
    )
    present = {_normal(q.question) for q in result}
    for index, (question, priority, reason) in enumerate(generic, 1):
        if len(result) >= 3:
            break
        if _normal(question) not in present:
            result.append(ClientQuestion(
                id=f"question-g{index}", priority=priority,
                question=question, reason=reason,
            ))
            present.add(_normal(question))
    result.sort(key=lambda q: 0 if q.priority == "Blocker" else 1)  # stable within priority
    style_item = _find_style_item(items)
    normalized: list[ClientQuestion] = []
    for index, q in enumerate(result[:7], 1):
        reason = q.reason
        related_item_id = q.related_item_id
        if _question_topic(q.question) == "visual_style" and _TIMELINE_ITEM_TERMS.search(reason):
            if style_item is not None:
                reason = style_item.summary
                related_item_id = style_item.id
            else:
                reason = _DEFAULT_VISUAL_STYLE_REASON
                related_item_id = None
        normalized.append(q.model_copy(update={
            "id": f"question-{index}",
            "reason": _ensure_terminal_period(reason),
            "related_item_id": related_item_id,
        }))
    return normalized


def verify_candidates(
    raw_text: str,
    candidates: list[ExtractedItem],
    candidate_questions: list[ClientQuestion],
    mode: Mode,
    model_used: str | None = None,
    fallback_reason: str | None = None,
) -> AnalyzeResponse:
    """Apply quote gates and deterministic rules, then compile a safe brief.

    No output claim reaches a brief section or confirmed checklist row without a
    verified contiguous quote in the original input.
    """
    items: list[ExtractedItem] = []
    old_to_new: dict[str, str] = {}
    for index, candidate in enumerate(candidates, 1):
        new_id = f"item-{index}"
        old_to_new.setdefault(candidate.id, new_id)
        items.append(candidate.model_copy(deep=True, update={"id": new_id, "span_start": None, "span_end": None,
                                                              "title": candidate.title.rstrip(" ;:")}))
    questions = [q.model_copy(deep=True, update={"related_item_id": old_to_new.get(q.related_item_id, q.related_item_id)})
                 for q in candidate_questions]
    if _PROMPT_INJECTION_PATTERN.search(raw_text):
        questions = []

    quotes_verified = quotes_rejected = vague_downgraded = 0
    verified: list[ExtractedItem] = []
    for item in items:
        prefer_unnegated = item.category in {"deliverable", "feature"}
        if item.status == "Confirmed":
            spans = _find_all_spans(raw_text, item.exact_quote)
            if not spans:
                start, end, quote = None, None, None
            elif prefer_unnegated:
                start, end, quote = next(
                    ((s, e, q) for s, e, q in spans if not is_negated_inclusive(raw_text, s, e)),
                    spans[0],
                )
            else:
                start, end, quote = spans[0]
            if quote is None:
                item = item.model_copy(update={
                    "status": "Unclear", "provenance": "To be confirmed", "needs_human_review": True,
                    "exact_quote": None, "span_start": None, "span_end": None,
                    "verification_notes": [*item.verification_notes,
                        "Quote Gate: verbatim contiguous quote not found in source text; downgraded from Confirmed to Unclear."],
                })
                quotes_rejected += 1
            else:
                item = item.model_copy(update={
                    "exact_quote": quote, "span_start": start, "span_end": end,
                    "provenance": "Client Confirmed",
                })
                quotes_verified += 1
        elif item.status == "Unclear":
            if item.exact_quote is not None:
                spans = _find_all_spans(raw_text, item.exact_quote)
                if not spans:
                    start, end, quote = None, None, None
                elif prefer_unnegated:
                    start, end, quote = next(
                        ((s, e, q) for s, e, q in spans if not is_negated_inclusive(raw_text, s, e)),
                        spans[0],
                    )
                else:
                    start, end, quote = spans[0]
                if quote is not None:
                    item = item.model_copy(update={"exact_quote": quote, "span_start": start, "span_end": end})
                    quotes_verified += 1
                else:
                    item = item.model_copy(update={
                        "exact_quote": None, "span_start": None, "span_end": None,
                        "verification_notes": [*item.verification_notes,
                            "Quote Gate: supplied quote was not a verbatim contiguous source substring; quote cleared."],
                    })
                    quotes_rejected += 1
            item = item.model_copy(update={"provenance": "To be confirmed"})
        else:
            item = item.model_copy(update={
                "exact_quote": None, "span_start": None, "span_end": None,
                "provenance": "To be confirmed",
            })

        if (item.category in {"deliverable", "feature"}
                and item.span_start is not None and item.span_end is not None
                and is_negated_inclusive(raw_text, item.span_start, item.span_end)):
            # Negated requirements are exclusions, not unresolved scope claims.
            continue

        if (item.status == "Confirmed" and item.exact_quote
                and re.search(r"\d", item.exact_quote)
                and item.span_start is not None and item.span_end is not None):
            count_hedges = find_span_count_hedges(raw_text, item.span_start, item.span_end)
            if count_hedges:
                item = item.model_copy(update={
                    "status": "Unclear", "provenance": "To be confirmed", "needs_human_review": True,
                    "verification_notes": [*item.verification_notes,
                        f"Vagueness Override: flagged ambiguous count qualifier(s): {', '.join(count_hedges)}"],
                })
                vague_downgraded += 1
        if item.status == "Confirmed" and item.category == "date" and item.exact_quote:
            if not _CONCRETE_CALENDAR_DATE.search(item.exact_quote):
                tail = ""
                if item.span_end is not None:
                    raw_tail = raw_text[item.span_end:min(len(raw_text), item.span_end + 20)]
                    tail = re.split(r"[.!?;:\n]", raw_tail, maxsplit=1)[0]
                date_match = _TENTATIVE_DATE_PHRASE.search(f"{item.exact_quote} {tail}")
                if date_match:
                    item = item.model_copy(update={
                        "status": "Unclear", "provenance": "To be confirmed", "needs_human_review": True,
                        "verification_notes": [*item.verification_notes,
                            f"Vagueness Override: flagged tentative or non-concrete date wording ({date_match.group(0)})"],
                    })
                    vague_downgraded += 1
        if item.status == "Confirmed" and item.exact_quote:
            vague = list(dict.fromkeys(find_vague_terms(item.exact_quote) + find_vague_terms(item.summary)))
            if vague:
                item = item.model_copy(update={
                    "status": "Unclear", "provenance": "To be confirmed", "needs_human_review": True,
                    "verification_notes": [*item.verification_notes,
                        f"Vagueness Override: flagged ambiguous term(s): {', '.join(vague)}"],
                })
                vague_downgraded += 1
        if item.status == "Confirmed" and item.exact_quote:
            unquoted = find_unquoted_scope_terms(item.summary, item.title, raw_text)
            if unquoted:
                item = item.model_copy(update={
                    "needs_human_review": True,
                    "verification_notes": [*item.verification_notes,
                        f"Claim-Scope Guard: summary introduces unquoted scope term(s) ({', '.join(unquoted)}); verify client intent."],
                })
        verified.append(item)

    # Catch vague language omitted by an extractor, but leave any phrase already
    # covered by a verified item span to that item's existing status and notes.
    for label, pattern in _RESIDUAL_VAGUE_TERMS:
        for match in pattern.finditer(raw_text):
            if any(item.span_start is not None and match.start() < item.span_end and item.span_start < match.end()
                   for item in verified):
                continue
            category = "constraint" if label.lower() in {"affordable", "cheap", "reasonable"} else (
                "date" if label.lower() in {"asap", "quickly", "soon", "fast", "a couple of weeks", "a few weeks", "a few days", "before christmas", "if possible"} else "feature"
            )
            verified.append(ExtractedItem(
                id=f"item-{len(verified) + 1}", category=category,
                title=f"Unclear wording: {label}",
                summary=f'The source uses "{match.group(0)}" without measurable criteria.',
                status="Unclear", exact_quote=match.group(0), span_start=match.start(), span_end=match.end(),
                verification_notes=["Residual Vague-Term Sweep: caught unextracted ambiguous wording"],
                needs_human_review=False, provenance="To be confirmed",
            ))
            vague_downgraded += 1

    # A numeric budget and a distinct numeric amount, or an amount plus a free
    # claim, cannot both be true. Preserve their source spans but mark both open.
    budget_items = [i for i in verified if i.status == "Confirmed" and i.category == "constraint"
                    and i.exact_quote and _CURRENCY_AMOUNT.search(i.exact_quote)]
    numeric_budget_values = set()
    for item in budget_items:
        value_match = re.search(r"\d[\d,]*(?:\.\d+)?\s*[kK]?", item.exact_quote or "")
        if value_match:
            value = value_match.group(0).replace(",", "").strip().lower()
            numeric_budget_values.add(float(value[:-1]) * 1000 if value.endswith("k") else float(value))
    has_free_budget = bool(_FREE_BUDGET_CLAIM.search(raw_text))
    conflicted_budget_items = [item for item in budget_items if _item_has_conflicting_budget(item, raw_text)]
    source_budget_conflict = bool(budget_items) and len(_source_budget_amounts(raw_text)) >= 2
    budget_conflict = (bool(conflicted_budget_items) or source_budget_conflict or
                       len(numeric_budget_values) >= 2 or (bool(numeric_budget_values) and has_free_budget))
    if budget_conflict:
        for index, item in enumerate(verified):
            if item in budget_items and (item in conflicted_budget_items or source_budget_conflict or
                                         len(numeric_budget_values) >= 2 or has_free_budget):
                verified[index] = item.model_copy(update={
                    "status": "Unclear", "provenance": "To be confirmed", "needs_human_review": True,
                    "verification_notes": [*item.verification_notes,
                        _BUDGET_CONFLICT_NOTE],
                })

    # Multiple lexicon hits can describe the same exact source span; keep one card.
    unique_spans: set[tuple[str, int, int]] = set()
    deduplicated: list[ExtractedItem] = []
    for item in verified:
        span_key = (item.status, item.span_start, item.span_end)
        if item.span_start is not None and item.span_end is not None and span_key in unique_spans:
            continue
        if item.span_start is not None and item.span_end is not None:
            unique_spans.add(span_key)
        deduplicated.append(item)
    verified = deduplicated

    confirmed = [item for item in verified if item.status == "Confirmed"]
    gaps: list[ExtractedItem] = []
    for rule in DEPENDENCY_RULES:
        if rule["key"] == "concrete_deadline" and any(
            item.status == "Confirmed" and item.category == "date" for item in verified
        ):
            continue
        if _rule_is_settled(rule, raw_text, confirmed) or _already_represented(rule, verified):
            continue
        title, summary = rule["title"], rule["summary"]
        if rule["key"] == "scope_pages" and (_has_named_pages(verified) or any(
            item.status == "Confirmed" and item.category == "deliverable"
            and re.search(r"\b\d+\b.{0,30}\b(pages?|screens?)\b", item.exact_quote or "", re.I)
            for item in verified
        )):
            title = "Specific page names and content breakdown"
            summary = "Confirm the name and content of each required page or screen."
        elif rule["key"] == "commerce_flow" and _has_confirmed_gateway(raw_text, confirmed):
            summary = "Confirm how order fulfillment, shipping or pickup, and inventory will be handled."
        gap = ExtractedItem(
            id=f"item-{len(verified) + 1}", category=rule["category"], title=title,
            summary=summary, status="Missing", exact_quote=None,
            verification_notes=[f"Dependency Rule: {rule['key']}"], needs_human_review=False,
            provenance="To be confirmed",
        )
        verified.append(gap)
        gaps.append(gap)

    compiled_questions = _candidate_questions(questions, verified, raw_text=raw_text)
    if budget_conflict:
        compiled_questions = _prioritize_budget_conflict_question(compiled_questions, verified)
    kickoff_ready = (
        any(item.status == "Confirmed" for item in verified)
        and not any(item.status in {"Unclear", "Missing"} for item in verified)
    )
    if kickoff_ready:
        compiled_questions = [
            question.model_copy(update={"priority": "Clarifier"})
            if question.priority == "Blocker" else question
            for question in compiled_questions
        ]
    stats = VerificationStats(
        total_candidates=len(verified),
        confirmed_count=sum(i.status == "Confirmed" for i in verified),
        unclear_count=sum(i.status == "Unclear" for i in verified),
        missing_count=sum(i.status == "Missing" for i in verified),
        quotes_verified=quotes_verified,
        quotes_rejected_or_downgraded=quotes_rejected,
        vague_terms_downgraded=vague_downgraded,
        claim_scope_flagged=sum(item.needs_human_review for item in verified),
        dependency_gaps_added=len(gaps),
    )
    return AnalyzeResponse(
        mode=mode, model_used=model_used, fallback_reason=fallback_reason,
        original_text=raw_text, items=verified, brief_sections=_brief_sections(verified),
        deliverables_checklist=_checklist(verified, gaps), client_questions=compiled_questions,
        verification_stats=stats,
    )
