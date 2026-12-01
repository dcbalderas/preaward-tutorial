from enum import StrEnum

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

class Severity(StrEnum):
    BLOCKER = "blocker"
    FIXABLE = "fixable"
    ADVISORY = "advisory"

class AgentId(StrEnum):
    A1_PARSER = "A1"
    A2_EXTRACTOR = "A2"
    A3_CHECKER = "A3"
    A4_VERIFIER = "A4"
    A5_COMPLETENESS = "A5"
    A6_TEAM_ROLES = "A6"

class Anchor(BaseModel):
    doc_id: str
    page: int = Field(ge=1, description="1-based, as a human reads it off the PDF")
    bbox: tuple[float, float, float, float] | None = None

class TextBlock(BaseModel):
    model_config = ConfigDict(frozen=True)
    text: str
    anchor: Anchor


class ParsedDoc(BaseModel):
    model_config = ConfigDict(frozen=True)
    doc_id: str
    page_count: int = Field(ge=1)
    blocks: list[TextBlock] = Field(default_factory=list)
    unreadable_pages: list[int] = Field(default_factory=list)

class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rule_id: str
    clause_ref: str
    description: str
    severity: Severity
    typical_fix_minutes: int | None = None
    checkable: bool = True
    note: str | None = None
    owning_agent: str | None = None

class Finding(BaseModel):
    model_config = ConfigDict(frozen=True)
    rule_id: str
    clause_ref: str
    anchor: Anchor
    what_is_wrong: str
    what_to_do: str
    severity: Severity
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    found_by: AgentId
    quote: str | None = None
    pack_id: str | None = None

class RequiredDocument(BaseModel):
    doc_type: str
    rule_id: str
    description: str
    clause_ref: str          # so a MISSING document can still cite a clause

class Deliverable(BaseModel):
    key: str
    description: str

class RulePack(BaseModel):
    pack_version: str
    call_id: str
    language: Literal["es", "en"]
    rules: list[Rule]
    required_documents: list[RequiredDocument] = Field(default_factory=list)
    minimum_deliverables: list[Deliverable] = Field(default_factory=list)

