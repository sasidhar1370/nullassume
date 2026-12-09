"""Deterministic wording and dependency rules for the brief compiler."""

import re


def _term_pattern(term: str) -> re.Pattern[str]:
    phrase = r"\s+".join(re.escape(part) for part in term.split())
    return re.compile(rf"(?<!\w){phrase}(?!\w)", re.IGNORECASE)


VAGUE_TERM_LABELS = (
    "modern", "simple", "clean", "nice", "sleek", "attractive", "professional", "premium", "snappy",
    "polished", "quickly", "fast", "asap", "soon", "urgent", "affordable", "cheap",
    "budget-friendly", "reasonable", "user-friendly", "easy to use",
    "basic", "standard", "etc", "and more", "similar", "something like", "next month",
    "few pages", "small site", "intuitive", "beautiful", "elegant", "robust", "scalable",
    "high-quality", "seamless", "engaging", "innovative", "lightweight", "flexible",
    "appropriate", "as soon as possible", "soon as possible", "a lot", "many", "several",
    "various", "a couple of weeks", "a few weeks", "a few days", "before christmas", "if possible",
)
VAGUE_TERMS = tuple((label, _term_pattern(label)) for label in VAGUE_TERM_LABELS)

CLAIM_SCOPE_LABELS = (
    "responsive", "mobile", "seo", "cms", "database", "sql", "auth", "authentication",
    "login", "signup", "payment", "stripe", "razorpay", "checkout", "cart", "inventory",
    "admin", "dashboard", "hosting", "domain", "analytics", "api", "integration",
    "multilingual", "dark mode", "accessibility", "wcag", "ssl", "cloud", "user roles",
    "permissions", "data export", "email notifications", "search", "filtering", "upload",
    "subscription", "booking", "delivery", "order fulfillment", "oauth2", "postgresql", "redis",
    "graphql", "docker", "aws", "microservices", "hipaa", "gdpr",
)
CLAIM_SCOPE_TERMS = tuple((label, _term_pattern(label)) for label in CLAIM_SCOPE_LABELS)

_CLAUSE_BOUNDARY = re.compile(
    r"[.!?;:\n]+|\b(?:but|however|although)\b"
    r"|,\s*(?=(?:we|i|you|they|our\s+team|the\s+client)\s+(?:need|want|would\s+like|require|prefer|expect|will|are\s+looking)\b|(?:just|please)\s+(?:build|create|make|design|develop|include|add)\b)",
    re.I,
)
_WINDOW_BOUNDARY = re.compile(r"(?<!\bapprox)(?<!\bRs)\.[.!?;:\n]*|[!?;:\n]+|(?<!\d),|,(?!\d)", re.I)
_NEGATION_CUE = re.compile(
    r"\b(?:no|not|do\s+not|don['’]t|without|exclude|excluding|skip|no\s+need\s+for)\b",
    re.I,
)
_NEGATION_IDIOMS = re.compile(
    r"\b(?:do\s+not|don['’]t)\s+hesitate\b|\bno\s+worries\b|\bno\s+later\s+than\b|\bnot\s+sure\b|\bno\s+problem\b|\bnot\s+only\b",
    re.I,
)
_COUNT_HEDGE_PATTERNS = (
    ("around", re.compile(r"\baround\b.{0,25}?\b\d+(?:[.,]\d+)?\b", re.I)),
    ("about", re.compile(r"\babout\b.{0,25}?\b\d+(?:[.,]\d+)?\b", re.I)),
    ("roughly", re.compile(r"\broughly\b.{0,25}?\b\d+(?:[.,]\d+)?\b", re.I)),
    ("approx", re.compile(r"\bapprox(?:imately)?\.?(?=\s|$).{0,25}?\b\d+(?:[.,]\d+)?\b", re.I)),
    ("maybe", re.compile(r"\bmaybe\b.{0,25}?\b\d+(?:[.,]\d+)?\b", re.I)),
    ("or so", re.compile(r"\b\d+(?:[.,]\d+)?\b.{0,25}?\bor\s+so\b", re.I)),
    ("ish", re.compile(r"\b\d+(?:[.,]\d+)?\s*[- ]?ish\b", re.I)),
)


def is_negated_match(text: str, match: re.Match[str]) -> bool:
    """Return whether a regex match falls under a negation cue in its clause.

    Commas remain inside a clause so negation carries across coordinated lists
    such as ``no blog, payments, or login``. Sentence and contrast boundaries
    stop the cue from affecting later independent statements.
    """
    return is_negated_span(text, match.start(), match.end())


def is_negated_span(text: str, start: int, end: int) -> bool:
    """Return whether the text span falls under a negation cue in its clause."""
    clause_start = 0
    for boundary in _CLAUSE_BOUNDARY.finditer(text, 0, start):
        clause_start = boundary.end()
    prefix = _NEGATION_IDIOMS.sub(" ", text[clause_start:start])
    return bool(_NEGATION_CUE.search(prefix))


def is_negated_inclusive(text: str, start: int, end: int) -> bool:
    """Detect a negation cue before or inside the quoted item span."""
    clause_start = 0
    for boundary in _CLAUSE_BOUNDARY.finditer(text, 0, start):
        clause_start = boundary.end()
    span_text = _NEGATION_IDIOMS.sub(" ", text[clause_start:end])
    return bool(_NEGATION_CUE.search(span_text))


def has_unnegated_match(text: str, pattern: re.Pattern[str]) -> bool:
    """Return whether a trigger pattern occurs outside negated clauses."""
    return any(not is_negated_match(text, match) for match in pattern.finditer(text))


def clause_window(text: str, start: int, end: int, radius: int = 25) -> str:
    """Return a bounded snippet around [start:end] within the same sentence/clause."""
    left = max(0, start - radius)
    for boundary in _WINDOW_BOUNDARY.finditer(text, left, start):
        left = boundary.end()
    right_limit = min(len(text), end + radius)
    right_match = _WINDOW_BOUNDARY.search(text, end, right_limit)
    right = right_match.start() if right_match else right_limit
    return text[left:right]


_PREFIX_HEDGE = re.compile(
    r"\b(around|about|roughly|approx(?:imately)?\.?|maybe)\s*(?:(?:₹|\$|€|£|Rs\.?|INR|USD|EUR|GBP)\s*)?$",
    re.I,
)
_INNER_PREFIX_HEDGE = re.compile(
    r"\b(around|about|roughly|approx(?:imately)?\.?|maybe)\s+(?:(?:₹|\$|€|£|Rs\.?|INR|USD|EUR|GBP)\s*)?\d",
    re.I,
)
_SUFFIX_HEDGE = re.compile(r"^\s*(?:or\s+so\b|[- ]?ish\b)", re.I)
_INNER_SUFFIX_HEDGE = re.compile(
    r"\b\d+(?:[.,]\d+)?(?:\s+\w+){0,2}\s+or\s+so\b|\b\d+(?:[.,]\d+)?\s*[- ]?ish\b",
    re.I,
)


def find_count_hedges(text: str) -> list[str]:
    """Find approximation qualifiers attached to nearby numeric counts."""
    return [label for label, pattern in _COUNT_HEDGE_PATTERNS if pattern.search(text)]


def _normalize_hedge_label(raw: str) -> str:
    cleaned = raw.lower().rstrip(".")
    return "approx" if cleaned.startswith("approx") else cleaned


def find_span_count_hedges(text: str, start: int, end: int) -> list[str]:
    """Detect approximation hedges directly modifying the numeric span [start:end]."""
    left_limit = max(0, start - 20)
    left = left_limit
    for boundary in _WINDOW_BOUNDARY.finditer(text, left_limit, start):
        left = boundary.end()
    prefix = text[left:start]

    right_limit = min(len(text), end + 15)
    right_match = _WINDOW_BOUNDARY.search(text, end, right_limit)
    right = right_match.start() if right_match else right_limit
    suffix = text[end:right]

    span_text = text[start:end]
    hedges: list[str] = []
    for match in (_PREFIX_HEDGE.search(prefix), _INNER_PREFIX_HEDGE.search(span_text)):
        if match:
            hedges.append(_normalize_hedge_label(match.group(1)))
    suffix_match = _SUFFIX_HEDGE.search(suffix)
    if suffix_match:
        hedges.append("or so" if "or" in suffix_match.group(0).lower() else "ish")
    for inner_match in _INNER_SUFFIX_HEDGE.finditer(span_text):
        hedges.append("or so" if "or" in inner_match.group(0).lower() else "ish")
    return list(dict.fromkeys(hedges))

DEPENDENCY_RULES = (
    {
        "key": "scope_pages", "title": "Exact deliverables and page or screen breakdown",
        "summary": "Confirm the exact deliverables and the required page or screen breakdown.",
        "category": "deliverable", "priority": "Blocker",
        "question": "Which pages, screens, and deliverables are included in the project?",
        "reason": "The delivery scope needs a concrete breakdown before work can be estimated.",
        "required": (re.compile(r"\b\d+[\s-]+(?:pages?|screens?)\b|\b(?:page|screen)\s+(?:list|breakdown|count)\b", re.I),),
    },
    {
        "key": "content_ownership", "title": "Content and brand asset ownership",
        "summary": "Confirm who supplies copy, images, logos, and other branding assets.",
        "category": "responsibility", "priority": "Blocker",
        "question": "Who will provide the copy, images, logo, and other brand assets?",
        "reason": "Content and brand assets affect both the schedule and the work required.",
        "required": (re.compile(r"\b(?:provid(?:e|es|ed|ing)|suppl(?:y|ies|ied|ying)|deliver(?:ed|s|ing)?|sen(?:d|ds|t|ding)|create|write|own(?:s|ed)?|responsible for)\b.{0,70}\b(content|copy|text|images?|photos?|logos?|branding|brand assets?)\b|\b(content|copy|text|images?|photos?|logos?|branding|brand assets?)\b.{0,70}\b(?:provid(?:e|es|ed|ing)|suppl(?:y|ies|ied|ying)|deliver(?:ed|s|ing)?|sen(?:d|ds|t|ding)|create|write|own(?:s|ed)?|responsible for)\b", re.I),),
    },
    {
        "key": "concrete_deadline", "title": "Concrete target date and milestones",
        "summary": "Confirm a specific launch date or milestone schedule.",
        "category": "date", "priority": "Blocker",
        "question": "What is the specific target launch date, and are there milestone dates?",
        "reason": "A concrete schedule is needed to plan and confirm delivery.",
        "required": (re.compile(r"\b(?:20\d{2}-\d{2}-\d{2}|(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+\d{1,2}(?:st|nd|rd|th)?|\d{1,2}(?:st|nd|rd|th)?\s+(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?))\b", re.I),),
    },
    {
        "key": "definition_of_done", "title": "Definition of done and launch handoff",
        "summary": "Confirm acceptance criteria, hosting and domain ownership, and launch handoff responsibilities.",
        "category": "responsibility", "priority": "Clarifier",
        "question": "What will count as done, and who owns hosting, the domain, and launch handoff?",
        "reason": "Acceptance and launch ownership are not yet explicit.",
        "required": (
            re.compile(r"\b(definition of done|acceptance criteria|done when|done means|completion criteria)\b", re.I),
            re.compile(r"\b(domain ownership|owns? (?:the )?domain|domain (?:is )?(?:owned|provided) by|who owns (?:the )?domain)\b", re.I),
            re.compile(r"\b(hosting ownership|owns? (?:the )?hosting|hosting (?:is )?(?:owned|provided|managed) by|who owns (?:the )?hosting)\b", re.I),
            re.compile(r"\b(handoff|hand-off|handover|hand-over|launch handoff)\b", re.I),
        ),
    },
    {
        "key": "commerce_flow", "title": "Payment and order fulfillment flow",
        "summary": "Confirm the payment gateway and how orders, fulfillment, and inventory will be handled.",
        "category": "feature", "priority": "Blocker",
        "question": "Which payment method or gateway should customers use, and how will orders and inventory be handled?",
        "reason": "Online sales need a defined payment and fulfillment flow.",
        "trigger": re.compile(r"\b(order|ordering|e-?commerce|shop|store|cart|payment|checkout|sell)\b", re.I),
        "required": (
            re.compile(r"\b(payment gateway|stripe|razorpay|paypal|square|upi|authorize\.net|checkout\.com)\b", re.I),
            re.compile(r"\b(fulfillment|fulfilment|inventory|order flow|order management|pickup|delivery|orders? (?:are|will be|handled|processed|sent))\b", re.I),
        ),
    },
    {
        "key": "portal_roles", "title": "Portal roles, permissions, and data management",
        "summary": "Confirm user roles, permissions, and data export or management needs.",
        "category": "feature", "priority": "Blocker",
        "question": "Who will use the portal, what permissions should each role have, and what data needs managing or exporting?",
        "reason": "Registration and admin portals need clear access and data-management rules.",
        "trigger": re.compile(r"\b(login|portals?(?!folio)|dashboard|admin|register|registration|(?:user|member|customer|student|attendee)\s+accounts?|create\s+(?:an?\s+)?account|account\s+(?:login|portal|creation|registration|management|settings)|member|auth(?:entication)?)\b", re.I),
        "required": (
            re.compile(r"\b(user roles?|administrator role|admin role|organizer role|attendee role)\b", re.I),
            re.compile(r"\b(permissions?|access levels?)\b", re.I),
            re.compile(r"\b(data export|data management|manage signups|manage registrations|export signups|export registrations)\b", re.I),
        ),
    },
    {
        "key": "existing_site_access", "title": "Existing site access and content migration",
        "summary": "Confirm access to the current domain and codebase and identify content to migrate.",
        "category": "constraint", "priority": "Blocker",
        "question": "Can you provide access to the current domain and codebase, and what content should be migrated?",
        "reason": "A rebuild or redesign depends on access and migration scope.",
        "trigger": re.compile(r"\b(redesign|revamp|rebuild|update existing|existing site)\b", re.I),
        "required": (
            re.compile(r"\b(access to (?:the )?(?:current|existing) domain|current domain access)\b", re.I),
            re.compile(r"\b(codebase|source code|repository access)\b", re.I),
            re.compile(r"\b(content migration|migrate content|content to migrate|migration plan)\b", re.I),
        ),
    },
)
