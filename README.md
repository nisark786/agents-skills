# Agent engineering skills

Version-aware frontend and backend reference library for AI coding agents.

Start with [AGENTS.md](AGENTS.md). For domain-specific material use [frontend/index.md](frontend/index.md) or [backend/index.md](backend/index.md). Discoverable entry points live under skills/; their relative links point to the existing library, which should remain available when installing these skills.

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
