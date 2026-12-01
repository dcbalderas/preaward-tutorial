# Pre-award screening — a multi-agent tutorial

Build a system that reads a grant call, writes down its rules, screens an application
against them, and refuses to report anything it cannot prove.

Ten sessions, roughly 1.5 hours each — nine of them required, the last optional. By the end
it runs on Azure, orchestrated with LangGraph, with a web page you can send to a colleague.

**Start here: [`planning/steps/README.md`](planning/steps/README.md)**

## The agents

| agent | model | in → out |
|---|---|---|
| Parser | no | PDF → blocks of text, each with a page number |
| Call Extractor | yes | the funder's convocatoria and TdR → a rule pack |
| Institution Extractor | yes | your institution's lineamientos → a second rule pack |
| Checker | yes | one rule + the application → a finding, with the words it relied on |
| Verifier | no | drops any finding whose quote is not on the page it cites |
| Reconciler *(optional)* | yes | where the two rule packs contradict each other |

Three of them use a language model and two do not. Knowing which problems need one is most
of what this course teaches.

Two authorities, because that is the real shape of the problem: a proposal must satisfy the
funder *and* the institution, and the two were written without consulting each other.

## The domain

Secihti's **Ciencia Básica y de Frontera 2025** call: five pages of convocatoria, twenty
pages of Términos de Referencia, and a published FAQ — plus your own institution's
lineamientos. Before a proposal is submitted, a pre-award officer checks it against all of
them. That check is administrative, slow, and almost entirely decidable from the documents —
which makes it a good first problem for agents and a bad one for guesswork.

Every application in `samples/` is synthetic. A real one is personal data and does not belong
in a repository, including as a test fixture. The institutional documents are not in the
repository either; see session 4.

## Requirements

- Python 3.12
- [uv](https://docs.astral.sh/uv/)
- An Azure subscription you can create resources on (from session 3)

Sessions 0–2 need none of the above beyond Python and git.

## Layout

```
planning/steps/     the ten session guides
src/preaward/
  domain/           the model: Anchor, Rule, Finding, RulePack
  parser.py         PDF → ParsedDoc
  agents/           extractor, checker, verifier, reconciler
  graph.py          the LangGraph pipeline
  app.py            the HTTP API
  static/           one HTML file — the interface
rules/              the hand-written rule pack — session 6's answer key
samples/            eleven generated application packages (gitignored, regenerate them)
scripts/            sample generator, pack validator, extractor grading
infra/              Azure provisioning and deployment
institution/        your institution's own documents (gitignored)
```
