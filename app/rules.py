"""Deterministic wording and dependency rules for the brief compiler."""

import re


def _term_pattern(term: str) -> re.Pattern[str]:
    phrase = r"\s+".join(re.escape(part) for part in term.split())
    return re.compile(rf"(?<!\w){phrase}(?!\w)", re.IGNORECASE)


VAGUE_TERM_LABELS = (
    "modern", "simple", "clean", "nice", "sleek", "attractive", "professional",
    "polished", "quickly", "fast", "asap", "soon", "urgent", "affordable", "cheap",
    "budget-friendly", "reasonable", "user-friendly", "easy to use", "good", "best",
    "basic", "standard", "etc", "and more", "similar", "something like", "next month",
    "few pages", "small site", "intuitive", "beautiful", "elegant", "robust", "scalable",
    "high-quality", "seamless", "engaging", "innovative", "lightweight", "flexible",
    "appropriate", "as soon as possible", "soon as possible", "a lot", "many", "several",
    "some", "various",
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
        "trigger": re.compile(r"\b(order|ordering|e-?commerce|shop|store|cart|payment|bakery|checkout|sell)\b", re.I),
        "required": (
            re.compile(r"\b(payment gateway|stripe|razorpay|paypal|square|authorize\.net|checkout\.com)\b", re.I),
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
