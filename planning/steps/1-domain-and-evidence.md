# 1 — The domain, and why a finding must cite

**Session 1 · ~1.5 h · no cost · runs locally** · [all sessions](README.md) · [next →](2-the-parser.md)

## Why

Every session after this one produces findings. Before writing anything that finds, decide
what a finding *is* — because the decision is expensive to reverse and almost always made
badly.

The temptation is a string: `"El presupuesto no está desglosado."` It reads fine in a demo
and it is useless in an office. Which document? Which page? Which clause of the call says
so? Without those, nobody can act on it, and a model that invents one is indistinguishable
from a model that found one.

So this session builds four small classes, and spends most of its time on a single
constraint: **a `Finding` cannot be constructed without an anchor.** Not "should have one".
Cannot be built without one. By session 5 a language model will be producing these, and the
only reason it will produce citable ones is that the type refuses anything else.

## What you're building

```
src/preaward/domain/models.py
scripts/load_rules.py
rules/cdf-2025.yaml          (provided — copy it, don't write it)
```

### The vocabulary

Two enums, and they come first because everything below refers to them.

```python
from enum import StrEnum


class Severity(StrEnum):
    BLOCKER = "blocker"       # the proposal will be rejected
    FIXABLE = "fixable"       # wrong, but correctable before submission
    ADVISORY = "advisory"     # worth telling the applicant, not a defect


class AgentId(StrEnum):
    PARSER = "parser"
    CALL_EXTRACTOR = "call_extractor"
    INSTITUTION_EXTRACTOR = "institution_extractor"
    CHECKER = "checker"
    VERIFIER = "verifier"
    RECONCILER = "reconciler"      # optional session 10
```

`StrEnum` rather than `Enum`: members *are* strings, so they serialise into YAML and JSON
without a custom encoder, and `severity == "blocker"` is true. The values are the strings the
rule pack already uses.

Five agents, six with the optional one. Two of them extract rules — the funder publishes a
convocatoria, your institution publishes its own lineamientos, and a proposal has to satisfy
both. Session 4 builds them.

`RECONCILER` is listed now even though session 10 is optional. An unused enum member costs
nothing; editing an enum that findings have already been serialised against costs more.

These six are the only agents this system has. The provided pack arrives labelled `A5`, `A8`,
`A10` — names from a larger sixteen-agent design the pack was compiled under — and step 3
below strips those labels out, so nothing in the repository refers to an agent that doesn't
exist.

### One more piece of vocabulary

Three different models carry a clause reference, and in all three a blank one would break the
same invariant. Rather than three copies of the same check, define the constraint once as a
type:

```python
from typing import Annotated
from pydantic import AfterValidator


def _non_empty(v: str) -> str:
    ...                      # raise ValueError if blank; return v.strip()

ClauseRef = Annotated[str, AfterValidator(_non_empty)]
```

`Annotated[str, ...]` is still a `str` to everything that reads it — it just carries a
validator along. Use it for every `clause_ref` below, and the rule lives in one place.

The `return v.strip()` is worth having for its own sake: references arrive normalised, so in
session 6, when you compare an extracted pack's citations against the answer key, a stray
leading space isn't a mismatch.

### Where something is

```python
class Anchor(BaseModel):
    doc_id: str
    page: int = Field(ge=1, description="1-based, as a human reads it off the PDF")
    bbox: tuple[float, float, float, float] | None = None
```

`ge=1` is doing real work. PDF libraries count pages from zero; humans count from one. Fix
the convention here, in the type, and the conversion has exactly one home (session 2's
parser). A `page=0` anywhere downstream then fails loudly instead of sending someone to the
wrong page.

### What a parser can know

```python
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
```

`frozen=True` means these can't be modified after construction. A parsed document is
evidence; evidence that an agent can edit is not evidence.

`unreadable_pages` is for scanned pages with no text layer. An empty page and a page you
couldn't read are different facts, and an agent that confuses them reports "nothing wrong"
about a page it never saw.

### What must be true

```python
class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rule_id: str
    clause_ref: str
    description: str
    severity: Severity
    typical_fix_minutes: int | None = None
    checkable: bool = True
    note: str | None = None
```

`description` holds a sentence from the call's own documents, not a paraphrase. In session 4
your Extractor will produce these, and in session 6 you will grade it — both are much easier
when the field is supposed to contain the source's words.

`checkable` marks the rules that can be decided from the documents at all. Six of the
twenty-nine cannot: they need a lookup in a registry the system never sees, and a stated CVU
is a claim rather than evidence. Carrying that distinction in the pack is what stops anyone
measuring an agent against rules nothing could answer.

`extra="forbid"` makes a typo in the YAML an error rather than a silently ignored key. It is
also why step 3 strips `owning_agent` from the pack: the field would otherwise have to exist
on this model purely to be ignored.

### What went wrong

```python
class Finding(BaseModel):
    model_config = ConfigDict(frozen=True)
    rule_id: str
    clause_ref: str
    anchor: Anchor                       # REQUIRED — no default, not Optional
    what_is_wrong: str
    what_to_do: str
    severity: Severity
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    found_by: AgentId
    quote: str | None = None             # the verbatim text relied on; session 5 fills it
    pack_id: str | None = None           # which authority's rule this is; session 5 fills it
```

Two fields are carried now and filled later. `quote` holds the verbatim text the claim rests
on, and session 6's Verifier checks it against the page. `pack_id` records *whose* rule was
broken — the funder screens against its convocatoria, the institution against its own
lineamientos, and from session 4 you extract both. A finding that doesn't say which
authority it answers to cannot be acted on, because the two are fixed in different ways.

Add a validator on `clause_ref` that rejects empty or whitespace-only strings. Three lines,
and it closes the gap between "has a clause_ref field" and "cites a clause".

Note what is *not* here: no `is_valid`, no `status`, no `reviewed_by`. A finding is one
claim about one document. Everything else is somebody else's job.

### What the call demands be submitted

A pack is more than a list of rules. The call also names the documents that must be attached
and the commitments the project must make, and both are structured data rather than prose:

```python
class RequiredDocument(BaseModel):
    doc_type: str             # "protocolo"
    rule_id: str              # the rule that is broken when it's absent
    description: str          # what the call calls it
    clause_ref: str           # so a MISSING document can still cite a clause


class Deliverable(BaseModel):
    key: str                  # "articulo"
    description: str          # "Al menos un artículo publicado o aceptado"
```

`RequiredDocument.rule_id` is the one that repays thought. A missing document is a violation
of a specific rule, and that rule has an owner, a severity and a clause. Carrying the id here
means the check can be one loop over the list rather than a branch per document — and when
the call changes its required annexes, you edit the pack and not the code.

`clause_ref` is carried separately because a missing document has no page to cite. The
finding anchors to the manifest and cites this clause, which is the only reason the evidence
invariant survives the one case where there is no document to point at.

### The pack

```python
class RulePack(BaseModel):
    pack_version: str
    call_id: str
    language: Literal["es", "en"]
    rules: list[Rule]
    required_documents: list[RequiredDocument] = Field(default_factory=list)
    minimum_deliverables: list[Deliverable] = Field(default_factory=list)
```

Do **not** set `extra="forbid"` here. The provided YAML also carries `sources`,
`compiled_by` and `compiled_at`, which are for humans. Pydantic ignores unknown keys by
default, which is the behaviour you want: a pack may document itself without the model having
an opinion.

But notice what that tolerance costs you, because it is a real trap and you will meet it.
Both new fields default to an empty list. If the YAML spells one of them differently — an
older pack used `entregables_minimos` — Pydantic silently gives you `[]`, the check that
loops over it finds nothing missing, and a blocker rule passes every application ever
submitted. No error, no warning, a wrong answer.

That is why the validator in a moment prints both counts. A number you can see is the cheapest
possible defence against a field that quietly isn't there.

`language` matters from session 5. The call is in Spanish, so the findings must be too — a
system that screens a Spanish call and reports in English makes every finding a translation
exercise before it is an action.

## Do it

### 1. Start the project

```bash
mkdir -p ~/Documents/Claude/preaward-tutorial && cd $_
uv init --name preaward
uv add pydantic pyyaml
mkdir -p src/preaward/domain rules scripts samples
touch src/preaward/__init__.py src/preaward/domain/__init__.py
```

Python 3.12. Not 3.13 — several things later in the course have not been verified against it.

### 2. Write `models.py`

The classes above, in that order. The enums first, because everything else refers to them.

### 3. Copy the rule pack

```bash
cp ../AzureAgents_AIApplications/rules/cdf-2025.yaml rules/
sed -i '/^\s*owning_agent:/d' rules/cdf-2025.yaml      # labels from a design this isn't
git diff --stat rules/cdf-2025.yaml                     # 29 lines gone, nothing else
```

Twenty-nine rules compiled by hand from the real Secihti call — its convocatoria, its
Términos de Referencia and its published FAQ. You are not writing these. In session 4 an
agent will try to produce the same thing from the same documents, and this file is how you
will know whether it succeeded.

The `sed` strips one field. The pack was compiled under a sixteen-agent design where each
rule named the specialist that owned it — `A5` completeness, `A8` budget — and this system
has one Checker that handles all of them. Leaving the labels in would mean carrying a field
on `Rule` that exists only to be ignored, and explaining it to every student who asks what
`A8` is. The pack should contain exactly what the system reads.

Keep the `note` fields. Those record *why* a rule is worded as it is — which FAQ-only rules
the office still has to confirm, which obligations are two requirements in one sentence — and
you will want them in session 6 when you are deciding whether an extracted rule is right.

Open it and read five or six rules before moving on. Notice that `clause_ref` names the
document as well as the section — `TdR §III.a.1.c`, not `§III.a.1.c`. The call is three
documents, and a citation that doesn't say which one fails at exactly the moment someone
tries to use it.

### 4. Write `load_rules.py`

```bash
uv run python scripts/load_rules.py rules/cdf-2025.yaml
```

It reads the YAML, builds a `RulePack`, and prints what it found: the call id, the pack
version, the language, how many rules, how many are `checkable`, a count by severity, and —
the part that matters — **the length and contents of both lists**:

```
  required_documents: 3 (solicitud, protocolo, carta_postulacion)
  minimum_deliverables: 4 (articulo, difusion, divulgacion, formacion_hcti)
```

Count from `len()`, names from a joined generator over `.doc_type` and `.key`. A bare `0` on
either line is the empty-list trap from above, stating itself. Exit non-zero if validation
fails, so this can go in a pre-commit hook later.

One more breakdown, by **source document** — the prefix of each rule's `clause_ref`, which you
are already splitting for the guard below:

```
  by source: Convocatoria=6, TdR=19, FAQ=4
```

This call is three documents, and that line tells you at a glance whether a pack read all of
them. It will matter in session 4, when an agent produces a pack of its own: one that cites
`TdR` nineteen times and `FAQ` never has not failed validation, and has still missed a whole
document. A count you print every run is how you notice.

If you are adapting a `load_rules.py` from elsewhere, this replaces any per-agent breakdown.
The provided pack labels rules `A5`, `A8`, `A10` from a larger sixteen-agent design, and in
this tutorial one Checker handles all of them — so the per-agent numbers describe a system
you are not building.

Three guards worth adding now, each about four lines:

- **a duplicate `rule_id`** — rules get keyed by id everywhere downstream, and a duplicate
  silently loses one of them
- **a `clause_ref` whose document prefix isn't in the pack's `sources`** — this turns the
  citation convention from something you remember into something enforced
- **a `required_documents` entry whose `rule_id` names no rule** — a one-character typo there
  makes the document unverifiable, and nothing else in the system will ever mention it

When a rule fails validation, print which rule and which field. `ValidationError.errors()`
gives you `loc` as a path like `("rules", 7, "severity")`; index back into the raw dict to
recover the `rule_id` so the message names the rule rather than its position.

### 5. Prove the invariant

A throwaway script, or just `python -i`:

```python
Finding(rule_id="R-X", clause_ref="TdR §1", what_is_wrong="...", what_to_do="...",
        severity=Severity.BLOCKER, found_by=AgentId.CHECKER)
```

Read the traceback. That is the system refusing to make a claim it cannot support, and it is
the only thing standing between session 5's model and a confident fabrication.

## Understand

**Severity belongs to the rule, not to the finding.** Whether a missing protocol is a
blocker was decided when someone read the call — not by the agent that noticed it was
missing. The `Finding` carries a copy so it can be displayed, but the value comes from the
`Rule`. Two agents disagreeing about how bad the same violation is would be a bug with
nowhere to fix it.

**A `Rule` and a `Finding` are different kinds of statement.** A rule is a standing
obligation: *the protocol must be a PDF under 4 MB*. A finding is a claim about one
document at one moment: *this protocol is 5.2 MB, page 1 of the manifest*. Beginners merge
them into one class with a nullable `violated` field, and then nothing can be reasoned
about: the pack stops being readable on its own, and findings can't be stored apart from
the rules that produced them.

**`frozen=True` is not fussiness.** In session 5 several agents will hold the same
`ParsedDoc` at once. If any of them can mutate it, a bug in one becomes a wrong answer in
another, with no trace of where it happened.

**Why `confidence` defaults to 1.0.** The Verifier in session 6 is plain Python — it either
finds the quote on the page or it doesn't. Checks that cannot be uncertain shouldn't have to
say so. Only the model-backed agent will ever set this below 1.

## Done when

```bash
uv run python scripts/load_rules.py rules/cdf-2025.yaml
```

prints 29 valid rules with a per-severity breakdown, **3 required documents and 4 minimum
deliverables with their names**, and exits 0 — and constructing a `Finding` without an
`anchor` raises a `ValidationError` naming the missing field.

If either of those two lines reads `0`, stop and find out why before going further. That is
the whole reason the line exists.

Commit as `session 1: domain model and the rule pack validator`.

## If it breaks

**`ValidationError: Input should be a valid dictionary`** on the whole pack — `yaml.safe_load`
returned a string, which means the file path was wrong and you read something else. Print
`type(pack)` before constructing.

**A rule fails on `severity`** — the YAML has a value your enum doesn't. Print the offending
value. If the pack says something reasonable that you didn't anticipate, the enum is wrong,
not the pack.

**`extra="forbid"` rejects a rule** over a key you didn't expect. Read the key before
deleting it: the hand-written pack carries `note` on several rules, and those notes record
why a rule was written the way it was.

**Everything validates but the count is wrong.** The pack has 29 rules. If you got fewer,
`rules:` is probably nested under something else in your reading of the YAML.

## Links

- [`rules/cdf-2025.yaml`](../../rules/cdf-2025.yaml) — the specification, and session 6's answer key
- [Pydantic validators](https://docs.pydantic.dev/latest/concepts/validators/) — for the `clause_ref` check
- [`StrEnum`](https://docs.python.org/3/library/enum.html#enum.StrEnum) — why these serialise cleanly
