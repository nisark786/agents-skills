---
name: security
description: "Threat-model or harden authentication, sensitive data, uploads, payments, dependency supply chain and trust boundaries. Don't use as the sole procedure for ordinary feature work; use authorization for detailed access policy."
---

# security

## Activation
Threat-model or harden authentication, sensitive data, uploads, payments, dependency supply chain and trust boundaries. Don't use as the sole procedure for ordinary feature work; use authorization for detailed access policy. If explicitly requested, honor the task scope; combine skills only when the changed boundary requires them.

## Inspect first
Identify assets, actors, entry points, data classification, dependencies and existing controls. Follow the [persistent engineering rules](../../AGENTS.md); do not replace existing project conventions without justification.

## Decision tree
Prefer established protocols and maintained libraries; select controls by threat and sensitivity, not checklist count.

## Workflow
1. Map abuse cases and control owners using risk-based OWASP ASVS guidance.
2. Apply least privilege, secure transport/session lifecycle, input validation, output encoding, egress restrictions and secrets management as applicable.
3. Verify negative cases, dependency provenance, redaction and incident/recovery paths.

## Application check
Identify sensitive fields, lawful project purpose, retention and deletion paths. Trace exposure through backups, analytics and support tools. Verify redaction and authorization with synthetic fixtures, including failure logs.

## Mandatory rules
Never expose secrets; enforce authorization and CSRF/XSS/SSRF protections where applicable; use Argon2id for new password hashes.

## Prohibited behaviors
Do not invent crypto, weaken controls to pass tests or claim compliance from documentation.

## Conditional references
Open only the matching reference(s); do not read the whole library by default. If a reference conflicts with an invariant or installed-version evidence, resolve the conflict before copying its example.
- [authentication.md](../../backend/authentication.md) — identity lifecycle.
- [authentication-patterns.md](../../frontend/authentication-patterns.md) — browser credentials.
- [validation-middleware.md](../../backend/validation-middleware.md) — request controls.
- [file-uploads.md](../../backend/file-uploads.md) — untrusted files.
- [payment-integration.md](../../frontend/payment-integration.md) — billing/webhooks.
- [deployment.md](../../backend/deployment.md) — supply chain.

## Verification gates
Run relevant negative security tests and advisory checks; disclose residual risk and unverified controls.

## Completion criteria
Report changed files or review findings, relevant decisions, actual verification results and unresolved risks. Do not claim completion of unexecuted checks. For read-only tasks do not modify project files.
