"""Strict request, extraction, verification, and response contracts."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Category = Literal["deliverable", "feature", "constraint", "date", "responsibility"]
ItemStatus = Literal["Confirmed", "Unclear", "Missing"]
Provenance = Literal["Client Confirmed", "To be confirmed", "User Edited"]
QuestionPriority = Literal["Blocker", "Clarifier"]
BriefKey = Literal[
    "overview", "deliverables", "features", "timeline", "constraints",
    "responsibilities", "definition_of_done",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", validate_assignment=True)


class AnalyzeRequest(StrictModel):
    raw_text: str
    force_fallback: bool = False

    @field_validator("raw_text")
    @classmethod
    def validate_raw_text(cls, value: str) -> str:
        trimmed_length = len(value.strip())
        if not 10 <= trimmed_length <= 10_000:
            raise ValueError("raw_text must contain between 10 and 10,000 non-whitespace characters")
        # Preserve original characters because evidence offsets index this string.
        return value


class ExtractedItem(StrictModel):
    id: str
    category: Category
    title: str
    summary: str
    status: ItemStatus
    exact_quote: str | None = None
    span_start: int | None = None
    span_end: int | None = None
    verification_notes: list[str] = Field(default_factory=list)
    needs_human_review: bool = False
    provenance: Provenance


class BriefField(StrictModel):
    key: BriefKey
    label: str
    value: str
    provenance: Provenance
    source_item_ids: list[str] = Field(default_factory=list)


class ChecklistItem(StrictModel):
    id: str
    text: str
    status: Literal["Confirmed", "To be confirmed"]
    provenance: Provenance
    exact_quote: str | None = None
    source_item_id: str | None = None


class ClientQuestion(StrictModel):
    id: str
    priority: QuestionPriority
    question: str
    reason: str
    related_item_id: str | None = None


class VerificationStats(StrictModel):
    total_candidates: int
    confirmed_count: int
    unclear_count: int
    missing_count: int
    quotes_verified: int
    quotes_rejected_or_downgraded: int
    vague_terms_downgraded: int
    claim_scope_flagged: int
    dependency_gaps_added: int


class AnalyzeResponse(StrictModel):
    mode: Literal["gemini_verified", "rule_fallback"]
    model_used: str | None = None
    fallback_reason: str | None = None
    original_text: str
    items: list[ExtractedItem]
    brief_sections: list[BriefField]
    deliverables_checklist: list[ChecklistItem]
    client_questions: list[ClientQuestion]
    verification_stats: VerificationStats


# Compact Gemini-only models keep computed offsets, provenance, notes, and defaults
# out of the provider response schema.
class LLMExtractedItem(StrictModel):
    category: Category
    title: str
    summary: str
    status: ItemStatus
    exact_quote: str | None


class LLMClientQuestion(StrictModel):
    priority: QuestionPriority
    question: str
    reason: str
    related_item_id: str | None


class LLMExtractionPayload(StrictModel):
    items: list[LLMExtractedItem]
    client_questions: list[LLMClientQuestion]
