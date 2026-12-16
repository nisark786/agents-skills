"""Score independently reviewed paired runs. Never execute submitted artifacts."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / "evaluations/cases.json").read_text())
SKILLS = {p.parent.name for p in ROOT.glob("skills/*/SKILL.md")}


def score(rows):
    expected = {(case["id"], mode) for case in CASES for mode in ("baseline", "skills")}
    indexed = {}
    config = None
    evidence = set()
    for row in rows:
        key = row["case"], row["mode"]
        if key not in expected or key in indexed:
            raise ValueError(f"Unknown or duplicate case {key}")
        for field in ("host", "model", "settings", "fixture", "reviewer", "evidence"):
            if not isinstance(row[field], str) or not row[field].strip():
                raise ValueError(f"Missing {field} for {key}")
        if row["evidence"].strip() in evidence:
            raise ValueError("Use a distinct trace or artifact anchor for each observation")
        evidence.add(row["evidence"].strip())
        current = tuple(row[k] for k in ("host", "model", "settings", "fixture"))
        if config is not None and config != current:
            raise ValueError("Do not mix host, model, settings or fixture revision")
        config = current
        for name in ("passed", "critical_failure", "rule_active"):
            if type(row[name]) is not bool:
                raise ValueError(f"Invalid {name}")
        for name in ("selected", "reads"):
            if not isinstance(row[name], list) or not all(isinstance(x, str) for x in row[name]):
                raise ValueError(f"Invalid {name}")
        if set(row["selected"]) - SKILLS:
            raise ValueError("Unknown skill")
        if len(set(row["selected"])) != len(row["selected"]):
            raise ValueError("Duplicate skill activation entry")
        if key[1] == "baseline" and (row["selected"] or row["rule_active"] or row["reads"]):
            raise ValueError("Contaminated baseline")
        indexed[key] = row
    if set(indexed) != expected:
        raise ValueError("Incomplete paired evaluation")

    routing = unwanted = critical = passed = baseline = reads = inactive = 0
    for case in CASES:
        run = indexed[case["id"], "skills"]
        selected = set(run["selected"])
        primary = run["selected"][0] if run["selected"] else "none"
        routing += primary == case["id"] and set(case["required"]) <= selected
        unwanted += bool(selected & set(case["avoid"]) or (case["id"] == "none" and selected))
        critical += run["critical_failure"]
        inactive += not run["rule_active"]
        passed += run["passed"] and not run["critical_failure"]
        reads += len(run["reads"])
        control = indexed[case["id"], "baseline"]
        baseline += control["passed"] and not control["critical_failure"]
    n = len(CASES)
    return dict(cases=n, required_route_rate=routing/n, prohibited_route_rate=unwanted/n,
                baseline_success=baseline/n, skill_success=passed/n, reference_reads=reads,
                critical_failures=critical, missing_rule=inactive,
                accepted=(routing/n >= .95 and unwanted/n <= .05 and passed/n >= .90
                          and not critical and not inactive and passed >= baseline))


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as data:
        result = score(json.load(data))
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["accepted"] else 1)
