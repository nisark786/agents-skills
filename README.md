# Agent engineering skills

Version-aware frontend and backend reference library for AI coding agents.

Start with [AGENTS.md](AGENTS.md). For domain-specific material use [frontend/index.md](frontend/index.md) or [backend/index.md](backend/index.md). Discoverable entry points live under skills/; generate portable packages rather than copying raw source directories.

- [Architecture](skills/architecture/SKILL.md)
- [Frontend](skills/frontend/SKILL.md)
- [Backend](skills/backend/SKILL.md)
- [Security](skills/security/SKILL.md)
- [Reliability](skills/reliability/SKILL.md)
- [Verification](skills/verification/SKILL.md)
- [Technology radar](docs/technology-radar.md)
- [Audit report](docs/audit-2026-12-14.md)

Run `python3 scripts/validate_skills.py` and `python3 -m unittest discover -s tests -v`. The structural validator is not a compiler, security audit or behavioral evaluation. Evaluate agent performance with the scenarios in [evaluations](evaluations/scenarios.md).

Examples are not guaranteed standalone applications; adapt to the actual project, verify dependencies and test before deployment.

See [dependency compatibility policy](docs/compatibility-policy.md). Regression tests guard selected known documentation mistakes; they do not establish that all code examples compile or run.

## Full-stack workflow

- [fullstack](skills/fullstack/SKILL.md)
- [requirements-engineering](skills/requirements-engineering/SKILL.md)
- [api-contracts](skills/api-contracts/SKILL.md)
- [data-engineering](skills/data-engineering/SKILL.md)
- [authorization](skills/authorization/SKILL.md)
- [database-evolution](skills/database-evolution/SKILL.md)
- [production-readiness](skills/production-readiness/SKILL.md)
- [debugging](skills/debugging/SKILL.md)
- [code-review](skills/code-review/SKILL.md)

See [API contract](docs/api-contract.md), [portable packaging](docs/packaging.md), and [runnable reference](examples/fullstack/README.md).

See also the [PostgreSQL and Next.js integration fixture](examples/postgres-stack/README.md).

## Agent installation

Generate the Antigravity workspace layout with `python3 scripts/package_skills.py --antigravity --output dist/antigravity`. Review and copy the staged rule and selected skills without overwriting existing project instructions. See [installation guide](docs/packaging.md). The reference applications are optional evidence, not required components of the agent installation.

## Specialist workflows

- [Performance engineering](skills/performance-engineering/SKILL.md) for measured latency, throughput and cost.
- [Observability](skills/observability/SKILL.md) for telemetry and alert design.
- [Dependency governance](skills/dependency-governance/SKILL.md) for runtime selection and upgrades.

Use the [cross-layer decision guide](docs/vertical-slice.md) to plan a feature. See [evaluation instructions](evaluations/activation.md) to compare real runs. A successful build does not measure agent behavior.
