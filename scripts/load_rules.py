"""Validate a rule pack against the domain model.

    uv run python scripts/load_rules.py rules/cdf-2025.yaml

Exits non-zero if any rule fails validation, so it works in a pre-commit hook.

The per-agent breakdown is the part worth reading. A pack where one agent owns
every rule is a pack that will only ever exercise one agent — which is how the
FID pack turned out, and why this one exists.
"""

import sys
from collections import Counter

import yaml
from pydantic import ValidationError

from preaward.domain.models import RulePack

with open(sys.argv[1], encoding="utf-8") as fh:     # ruff SIM115: no bare open()
    pack = yaml.safe_load(fh)

def sources_of(clause_ref: str) -> list[str]:
    """Every document a clause_ref names. 'Convocatoria §VI; TdR §VI' -> ['Convocatoria', 'TdR']"""
    return [part.strip().split(" ")[0] for part in clause_ref.split(";")]


errors = 0
try:
    rule_pack = RulePack(**pack)
    rules = rule_pack.rules
except ValidationError as e:
    for err in e.errors():
        loc = err["loc"]
        if len(loc) >= 2 and loc[0] == "rules" and isinstance(loc[1], int):
            rid = pack["rules"][loc[1]].get("rule_id", "<no rule_id>")
            field = ".".join(str(p) for p in loc[2:])
            print(f"rule {loc[1]} ({rid}) {field}: {err['msg']}")
        else:
            print(f"{'.'.join(str(p) for p in loc)}: {err['msg']}")
    sys.exit(1)

print(f"{rule_pack.call_id} @ {rule_pack.pack_version} [{rule_pack.language}]: "
      f"{len(rules)} valid")
print(f"  checkable: {sum(r.checkable for r in rules)}/{len(rules)}")
print(f"  unfixable: {sum(r.typical_fix_minutes is None for r in rules)}/{len(rules)}")

req_documents = ', '.join(rd.doc_type for rd in rule_pack.required_documents)
print(f"  required_documents: {len(rule_pack.required_documents)} ({req_documents})")
min_deliverables = ', '.join(md.key for md in rule_pack.minimum_deliverables)
print(f"  minimum_deliverables: {len(rule_pack.minimum_deliverables)} ({min_deliverables})")

by_severity = Counter(r.severity for r in rules)
print("  severity: " + ", ".join(f"{k}={v}" for k, v in sorted(by_severity.items())))

# A rule_id used twice silently loses one of them wherever rules are keyed by id.
rule_ids = (r.rule_id for r in rules)
dupes = [rid for rid, n in Counter(rule_ids).items() if n > 1]
if dupes:
    print(f"  DUPLICATE rule_id: {dupes}")
    errors += len(dupes)

# clause_ref is the evidence half of every finding. An unsourced one is a bug.
if "sources" in pack:
    known = set(pack["sources"])
    unsourced = sorted({s for r in rules for s in sources_of(r.clause_ref)}  - known)
    if unsourced:
        print(f"  clause_ref not matching any declared source: {unsourced}")
        errors += len(unsourced)

    counts = Counter({f: 0 for f in known})
    counts["RulesinMoreThanOneDocument"] = 0
    counts["None"] = 0
    
    for r in rules:
        matched = [source for source in known if source in sources_of(r.clause_ref)]
        if matched:
            if len(matched)>1:
                counts["RulesinMoreThanOneDocument"] += 1
            for f in matched:
                counts[f] += 1
        else:
            counts["None"] += 1

    for source, total in counts.items():
        print(f"{source}: {total}")


# Rules IDs for each required document must be checked against the existing rules
known_rule_ids = {r.rule_id for r in rules}
declared_rule_ids = {rd.rule_id for rd in rule_pack.required_documents}
unknown_rule_ids = sorted(declared_rule_ids - known_rule_ids)
if unknown_rule_ids:
    print(f"  required_documents rule_ids not found in rules: {unknown_rule_ids}")
    errors += len(unknown_rule_ids)

sys.exit(1 if errors else 0)